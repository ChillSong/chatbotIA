"""Entrenamiento y seleccion del clasificador de intenciones de CompuGuia.

Este modulo es el nucleo de IA del proyecto. Hace cuatro cosas, en orden:

1. Construye un `Pipeline` de scikit-learn que convierte texto en numeros y
   luego clasifica. Al ser un solo objeto, el entrenamiento y la inferencia
   aplican exactamente la misma transformacion (regla 2 de CLAUDE.md).
2. Compara dos clasificadores (regresion logistica y SVM lineal calibrada) con
   `GridSearchCV` sobre las MISMAS particiones de validacion cruzada.
3. Calcula el umbral de confianza tau con `cross_val_predict` usando solo
   train. Nunca se mira `data/test.csv` (regla 1).
4. Guarda `modelos/pipeline.joblib` y `modelos/metadata.json`.

Uso:
    python -m src.modelo.entrenar

Se ejecuta una sola vez; el pipeline queda versionado en el repositorio para
que nadie tenga que reentrenar para usar el chatbot.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from src.config import (
    DIR_COMPARACION,
    DIR_MODELOS,
    MARGEN_AMBIGUEDAD,
    N_PARTICIONES_CV,
    RANDOM_STATE,
    RUTA_METADATA,
    RUTA_PIPELINE,
    RUTA_TRAIN,
    UMBRAL_CONFIANZA,
)
from src.nlp.preprocesamiento import normalizar, tokenizar

# Etiqueta ficticia que representa "el bot no esta seguro y pedira aclaracion".
# No es una de las 16 intenciones: solo se usa al barrer el umbral.
ETIQUETA_ACLARACION = "__aclaracion__"

# Valores de tau que se prueban. Se descartan los extremos al interpretar el
# resultado: un tau optimo en 0.05 o en 0.95 significa que la curva no tiene
# un maximo util, y entonces se usa el valor por defecto documentado.
REJILLA_UMBRAL = np.round(np.arange(0.05, 0.96, 0.05), 2)

# Si el mejor tau cae fuera de este rango se considera un valor extremo.
RANGO_UMBRAL_ACEPTABLE = (0.20, 0.80)


# ---------------------------------------------------------------------------
# Construccion del pipeline
# ---------------------------------------------------------------------------


def vectorizador_palabras(min_df: int = 1) -> TfidfVectorizer:
    """TF-IDF sobre palabras y bigramas de palabras.

    Captura el vocabulario: "que es", "para que sirve", "diferencia entre".
    `sublinear_tf=True` aplica 1+log(tf) en vez de tf, de modo que repetir una
    palabra cinco veces no pesa cinco veces mas; en frases cortas como las
    nuestras eso evita que una repeticion domine el vector.
    """
    return TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 2),
        tokenizer=tokenizar,
        preprocessor=normalizar,
        sublinear_tf=True,
        min_df=min_df,
        token_pattern=None,  # explicito: se usa `tokenizer`, no el patron por defecto
    )


def vectorizador_caracteres() -> TfidfVectorizer:
    """TF-IDF sobre n-gramas de 3 a 5 caracteres dentro de cada palabra.

    Es la red de seguridad frente a erratas y variantes morfologicas:
    "procesadr" y "procesador" comparten casi todos sus trigramas, aunque como
    palabras completas no se parezcan en nada para el vectorizador anterior.
    `char_wb` no cruza fronteras de palabra, asi que no inventa n-gramas que
    unan el final de una palabra con el principio de la siguiente.
    """
    return TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        preprocessor=normalizar,
        sublinear_tf=True,
    )


def construir_pipeline(clasificador: Any) -> Pipeline:
    """Arma el pipeline completo: representacion numerica + clasificador."""
    caracteristicas = FeatureUnion(
        [
            ("palabras", vectorizador_palabras()),
            ("caracteres", vectorizador_caracteres()),
        ]
    )
    return Pipeline([("caracteristicas", caracteristicas), ("clasificador", clasificador)])


# ---------------------------------------------------------------------------
# Modelos candidatos y sus rejillas
# ---------------------------------------------------------------------------

# Parametros del vectorizador que se buscan para los dos modelos por igual.
# `caracteres: "drop"` apaga los n-gramas de caracteres: asi la busqueda decide
# con datos si el FeatureUnion aporta algo o si sobra.
REJILLA_REPRESENTACION: dict[str, list[Any]] = {
    "caracteristicas__palabras__min_df": [1, 2],
    "caracteristicas__caracteres": ["drop", vectorizador_caracteres()],
}


def modelos_candidatos() -> dict[str, tuple[Any, dict[str, list[Any]]]]:
    """Devuelve los dos modelos a comparar con su rejilla de hiperparametros.

    Modelo A, regresion logistica: produce probabilidades directamente, que es
    lo que necesita el umbral de confianza.

    Modelo B, SVM lineal: separa clases muy bien en espacios de muchas
    dimensiones, pero no da probabilidades. `CalibratedClassifierCV` las obtiene
    ajustando una funcion sobre sus margenes, con una validacion cruzada interna
    de 3 particiones.
    """
    return {
        "regresion_logistica": (
            LogisticRegression(max_iter=2000, random_state=RANDOM_STATE),
            {"clasificador__C": [0.1, 1, 10, 100]},
        ),
        "svm_lineal_calibrada": (
            CalibratedClassifierCV(
                LinearSVC(random_state=RANDOM_STATE),
                cv=3,
            ),
            {"clasificador__estimator__C": [0.01, 0.1, 1, 10]},
        ),
    }


# ---------------------------------------------------------------------------
# Resultado de un modelo
# ---------------------------------------------------------------------------


@dataclass
class ResultadoModelo:
    """Lo que se sabe de un modelo tras su busqueda en rejilla."""

    nombre: str
    mejores_parametros: dict[str, Any]
    f1_macro_media: float
    f1_macro_desviacion: float
    accuracy_media: float
    accuracy_desviacion: float
    log_loss_media: float
    segundos_entrenamiento: float
    busqueda: GridSearchCV = field(repr=False, default=None)

    def como_dict(self) -> dict[str, Any]:
        return {
            "nombre": self.nombre,
            "mejores_parametros": self.mejores_parametros,
            "f1_macro_cv": {
                "media": round(self.f1_macro_media, 4),
                "desviacion": round(self.f1_macro_desviacion, 4),
            },
            "accuracy_cv": {
                "media": round(self.accuracy_media, 4),
                "desviacion": round(self.accuracy_desviacion, 4),
            },
            "log_loss_cv": round(self.log_loss_media, 4),
            "segundos_entrenamiento": round(self.segundos_entrenamiento, 2),
        }


# ---------------------------------------------------------------------------
# Pasos del entrenamiento
# ---------------------------------------------------------------------------


def cargar_entrenamiento() -> tuple[list[str], list[str]]:
    """Lee data/train.csv y devuelve los textos y sus etiquetas.

    Nunca toca data/test.csv.
    """
    tabla = pd.read_csv(RUTA_TRAIN)
    faltantes = {"texto", "intencion"} - set(tabla.columns)
    if faltantes:
        raise ValueError(f"train.csv no tiene las columnas {faltantes}")
    return tabla["texto"].astype(str).tolist(), tabla["intencion"].astype(str).tolist()


def _texto_parametros(parametros: dict[str, Any]) -> dict[str, Any]:
    """Convierte los parametros a algo que quepa en un JSON legible."""
    legibles = {}
    for clave, valor in parametros.items():
        if isinstance(valor, (int, float, str, bool, type(None))):
            legibles[clave] = valor
        elif valor == "drop":
            legibles[clave] = "drop"
        else:
            legibles[clave] = type(valor).__name__
    return legibles


def buscar_mejor(
    nombre: str,
    clasificador: Any,
    rejilla_modelo: dict[str, list[Any]],
    textos: list[str],
    etiquetas: list[str],
    particiones: StratifiedKFold,
) -> ResultadoModelo:
    """Ejecuta GridSearchCV para un modelo y resume sus metricas de validacion."""
    rejilla = {**REJILLA_REPRESENTACION, **rejilla_modelo}
    busqueda = GridSearchCV(
        construir_pipeline(clasificador),
        param_grid=rejilla,
        scoring={
            "f1_macro": "f1_macro",
            "accuracy": "accuracy",
            "neg_log_loss": "neg_log_loss",
        },
        refit="f1_macro",
        cv=particiones,
        n_jobs=-1,
        error_score="raise",
    )

    inicio = time.perf_counter()
    busqueda.fit(textos, etiquetas)
    transcurrido = time.perf_counter() - inicio

    fila = busqueda.best_index_
    resultados = busqueda.cv_results_
    return ResultadoModelo(
        nombre=nombre,
        mejores_parametros=_texto_parametros(busqueda.best_params_),
        f1_macro_media=float(resultados["mean_test_f1_macro"][fila]),
        f1_macro_desviacion=float(resultados["std_test_f1_macro"][fila]),
        accuracy_media=float(resultados["mean_test_accuracy"][fila]),
        accuracy_desviacion=float(resultados["std_test_accuracy"][fila]),
        # neg_log_loss es negativo por convencion de scikit-learn (mas alto es
        # mejor); se invierte para reportar log-loss, donde mas bajo es mejor.
        log_loss_media=float(-resultados["mean_test_neg_log_loss"][fila]),
        segundos_entrenamiento=transcurrido,
        busqueda=busqueda,
    )


def elegir_modelo(
    resultados: list[ResultadoModelo],
) -> tuple[ResultadoModelo, str]:
    """Aplica la regla de seleccion y devuelve el ganador con su justificacion.

    Criterio principal: mayor F1 macro en validacion cruzada. Si la diferencia
    entre los dos es menor de 0.01 se considera un empate tecnico y se prefiere
    el de menor log-loss, porque el umbral de confianza del gestor de dialogo
    depende de que las probabilidades esten bien calibradas, no solo de que la
    clase mas probable sea la correcta.
    """
    ordenados = sorted(resultados, key=lambda r: r.f1_macro_media, reverse=True)
    primero, segundo = ordenados[0], ordenados[1]
    diferencia = primero.f1_macro_media - segundo.f1_macro_media

    if diferencia < 0.01:
        por_calibracion = min(ordenados, key=lambda r: r.log_loss_media)
        motivo = (
            f"Empate tecnico: la diferencia de F1 macro es {diferencia:.4f} (< 0.01). "
            f"Se elige {por_calibracion.nombre} por tener menor log-loss "
            f"({por_calibracion.log_loss_media:.4f}), es decir probabilidades mejor "
            f"calibradas, de las que depende el umbral de confianza."
        )
        return por_calibracion, motivo

    motivo = (
        f"{primero.nombre} gana por F1 macro: {primero.f1_macro_media:.4f} frente a "
        f"{segundo.f1_macro_media:.4f} (diferencia {diferencia:.4f} >= 0.01)."
    )
    return primero, motivo


def barrer_umbral(
    pipeline: Pipeline,
    textos: list[str],
    etiquetas: list[str],
    particiones: StratifiedKFold,
) -> tuple[dict[float, float], float, bool]:
    """Calcula el umbral de confianza tau usando SOLO train.

    `cross_val_predict` entrena el pipeline cinco veces y, para cada frase,
    guarda la probabilidad que le asigno el modelo que NO la vio al entrenar.
    Son por tanto probabilidades honestas, sin fuga de datos.

    Para cada tau candidato se simula el comportamiento del bot: si la
    probabilidad maxima queda por debajo de tau, la prediccion se sustituye por
    la etiqueta ficticia de aclaracion. El F1 macro se mide solo sobre las 16
    intenciones reales, asi que pedir aclaracion cuenta como no haber acertado
    (baja el recall) pero no como haberse equivocado de clase.

    Devuelve la curva completa, el tau elegido y si hubo que usar el respaldo.
    """
    probabilidades = cross_val_predict(
        pipeline,
        textos,
        etiquetas,
        cv=particiones,
        method="predict_proba",
        n_jobs=-1,
    )
    clases = np.array(sorted(set(etiquetas)))
    maximas = probabilidades.max(axis=1)
    predichas = clases[probabilidades.argmax(axis=1)]
    reales = np.array(etiquetas)

    curva: dict[float, float] = {}
    for tau in REJILLA_UMBRAL:
        con_umbral = np.where(maximas >= tau, predichas, ETIQUETA_ACLARACION)
        curva[float(tau)] = float(
            f1_score(reales, con_umbral, labels=clases, average="macro", zero_division=0)
        )

    mejor_tau = max(curva, key=lambda t: curva[t])
    minimo, maximo = RANGO_UMBRAL_ACEPTABLE
    extremo = not (minimo <= mejor_tau <= maximo)
    if extremo:
        mejor_tau = UMBRAL_CONFIANZA

    return curva, mejor_tau, extremo


def medir_inferencia(pipeline: Pipeline, textos: list[str]) -> float:
    """Milisegundos que tarda el pipeline en clasificar una frase suelta.

    Se mide de una en una, no en lote, porque asi es como lo usara el chatbot:
    un mensaje del usuario por vez.
    """
    muestra = textos[:50]
    inicio = time.perf_counter()
    for texto in muestra:
        pipeline.predict_proba([texto])
    transcurrido = time.perf_counter() - inicio
    return (transcurrido / len(muestra)) * 1000


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------


def entrenar() -> dict[str, Any]:
    """Ejecuta el experimento completo y guarda el pipeline y la metadata."""
    print("=" * 72)
    print("CompuGuia - Fase 4: entrenamiento del clasificador de intenciones")
    print("=" * 72)
    print(f"Python       {sys.version.split()[0]}  ({platform.system()} {platform.machine()})")
    print(f"scikit-learn {sklearn.__version__}")
    print(f"numpy        {np.__version__}")
    print(f"Semilla      RANDOM_STATE = {RANDOM_STATE}")
    print()

    textos, etiquetas = cargar_entrenamiento()
    conteo = pd.Series(etiquetas).value_counts()
    print(f"Datos de entrenamiento: {len(textos)} frases, {conteo.size} intenciones")
    print(f"  frases por intencion: minimo {conteo.min()}, maximo {conteo.max()}")
    print(f"  archivo: {RUTA_TRAIN.name}  (test.csv no se abre en esta fase)")
    print()

    particiones = StratifiedKFold(
        n_splits=N_PARTICIONES_CV, shuffle=True, random_state=RANDOM_STATE
    )
    print(
        f"Validacion cruzada: StratifiedKFold({N_PARTICIONES_CV}, shuffle=True, "
        f"random_state={RANDOM_STATE}) - identica para los dos modelos"
    )
    print()

    resultados: list[ResultadoModelo] = []
    for nombre, (clasificador, rejilla_modelo) in modelos_candidatos().items():
        combinaciones = (
            len(rejilla_modelo[next(iter(rejilla_modelo))])
            * len(REJILLA_REPRESENTACION["caracteristicas__palabras__min_df"])
            * len(REJILLA_REPRESENTACION["caracteristicas__caracteres"])
        )
        print(f"[{nombre}] buscando en {combinaciones} combinaciones x {N_PARTICIONES_CV} particiones...")
        resultado = buscar_mejor(
            nombre, clasificador, rejilla_modelo, textos, etiquetas, particiones
        )
        resultados.append(resultado)
        print(f"    F1 macro   {resultado.f1_macro_media:.4f} +/- {resultado.f1_macro_desviacion:.4f}")
        print(f"    accuracy   {resultado.accuracy_media:.4f} +/- {resultado.accuracy_desviacion:.4f}")
        print(f"    log-loss   {resultado.log_loss_media:.4f}")
        print(f"    tiempo     {resultado.segundos_entrenamiento:.2f} s")
        print(f"    parametros {resultado.mejores_parametros}")
        print()

    ganador, motivo = elegir_modelo(resultados)
    print("-" * 72)
    print(f"Modelo elegido: {ganador.nombre}")
    print(f"  {motivo}")
    print("-" * 72)
    print()

    pipeline: Pipeline = ganador.busqueda.best_estimator_

    print("Calculando el umbral de confianza tau con cross_val_predict (solo train)...")
    curva, tau, extremo = barrer_umbral(pipeline, textos, etiquetas, particiones)
    mejor_de_la_curva = max(curva, key=lambda t: curva[t])
    print(f"  tau con mejor F1 macro: {mejor_de_la_curva:.2f} (F1 = {curva[mejor_de_la_curva]:.4f})")
    if extremo:
        print(
            f"  ese valor queda fuera del rango aceptable {RANGO_UMBRAL_ACEPTABLE}, "
            f"asi que se usa el respaldo documentado tau = {tau:.2f}"
        )
    print(f"  tau definitivo: {tau:.2f}")
    print(f"  margen de ambiguedad: {MARGEN_AMBIGUEDAD}")
    print()

    milisegundos = medir_inferencia(pipeline, textos)
    print(f"Tiempo de inferencia: {milisegundos:.2f} ms por frase")
    print()

    DIR_MODELOS.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, RUTA_PIPELINE)

    # Los dos candidatos se guardan tambien por separado. La evaluacion final
    # necesita los dos para dibujar las dos matrices de confusion, y sin esto
    # habria que reentrenar el perdedor solo para eso.
    DIR_COMPARACION.mkdir(parents=True, exist_ok=True)
    for resultado in resultados:
        joblib.dump(
            resultado.busqueda.best_estimator_,
            DIR_COMPARACION / f"{resultado.nombre}.joblib",
        )

    metadata = {
        "modelo_elegido": ganador.nombre,
        "motivo_de_la_seleccion": motivo,
        "hiperparametros": ganador.mejores_parametros,
        "umbral_confianza": round(float(tau), 2),
        "umbral_optimo_de_la_curva": round(float(mejor_de_la_curva), 2),
        "umbral_es_respaldo": bool(extremo),
        "curva_umbral": {f"{t:.2f}": round(f1, 4) for t, f1 in curva.items()},
        "margen_ambiguedad": MARGEN_AMBIGUEDAD,
        "intenciones": sorted(set(etiquetas)),
        "frases_entrenamiento": len(textos),
        "validacion_cruzada": {
            "tipo": "StratifiedKFold",
            "particiones": N_PARTICIONES_CV,
            "shuffle": True,
            "random_state": RANDOM_STATE,
            "metrica_de_seleccion": "f1_macro",
        },
        "modelos_comparados": [r.como_dict() for r in resultados],
        "milisegundos_por_frase": round(milisegundos, 2),
        "pipelines_comparados": {
            r.nombre: f"modelos/comparacion/{r.nombre}.joblib" for r in resultados
        },
        "versiones": {
            "python": sys.version.split()[0],
            "scikit-learn": sklearn.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "joblib": joblib.__version__,
        },
        "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "nota_test": (
            "Ninguna decision de esta fase se tomo mirando data/test.csv. "
            "El umbral se calculo con cross_val_predict sobre train."
        ),
    }
    RUTA_METADATA.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    for resultado in resultados:
        print(f"Guardado: modelos/comparacion/{resultado.nombre}.joblib")
    print(f"Guardado: {RUTA_PIPELINE.relative_to(RUTA_PIPELINE.parent.parent)}")
    print(f"Guardado: {RUTA_METADATA.relative_to(RUTA_METADATA.parent.parent)}")
    print()
    print("Fase 4 terminada. Ninguna decision se tomo mirando test.csv.")
    return metadata


if __name__ == "__main__":
    entrenar()
