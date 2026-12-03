"""Evaluacion final sobre `data/test.csv`.

Este es el UNICO modulo del proyecto que abre el conjunto de prueba, y lo hace
una sola vez, al final de todo (regla 1 de CLAUDE.md). Ninguna decision del
proyecto -modelo, hiperparametros, umbral, stopwords, reglas de dialogo- se
tomo mirando estos resultados: cuando este archivo se ejecuta, ya no queda nada
que decidir.

Por que importa tanto: si el conjunto de prueba se usa para elegir algo, deja
de medir lo que el modelo hara con frases nuevas y pasa a medir lo bien que se
ajusto a esas frases concretas. El numero sube y deja de significar nada.

Produce:

- accuracy, precision, recall y F1 macro de cada modelo,
- el `classification_report` por intencion,
- una matriz de confusion por modelo, en `docs/figuras/`,
- la lista de errores (texto, real, predicho, probabilidad) para analizarlos
  a mano, en `docs/evidencia/errores_test.csv`,
- un contraste de las confusiones observadas contra las hipotesis que se
  escribieron ANTES de entrenar, en `docs/diseno_conversacional.md`.

Uso:
    python -m src.modelo.evaluar
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

from src.config import (  # noqa: E402
    DIR_COMPARACION,
    DIR_DOCS,
    DIR_FIGURAS,
    RUTA_METADATA,
    RUTA_PIPELINE,
    RUTA_TEST,
)

DIR_EVIDENCIA = DIR_DOCS / "evidencia"

# Hipotesis de confusion registradas en docs/diseno_conversacional.md seccion 7,
# escritas antes de entrenar. Contrastarlas convierte el analisis de errores en
# una prueba de hipotesis y no en una lectura improvisada despues del hecho.
HIPOTESIS: list[tuple[str, str]] = [
    ("definicion", "utilidad"),
    ("funcionamiento", "definicion"),
    ("historia", "funcionamiento"),
    ("actualidad", "historia"),
    ("dato_curioso", "definicion"),
    ("tipos", "ejemplos"),
    ("capacidades", "sobre_el_bot"),
]


@dataclass
class ResultadoEvaluacion:
    nombre: str
    accuracy: float
    precision: float
    recall: float
    f1_macro: float
    reporte: str
    errores: pd.DataFrame
    confusiones: list[tuple[str, str, int]]


def cargar_prueba() -> pd.DataFrame:
    """Lee data/test.csv. Es la unica lectura de ese archivo en todo el proyecto."""
    if not RUTA_TEST.exists():
        raise SystemExit(
            f"\nNo existe {RUTA_TEST}.\n\n"
            "Lo escribe a mano un integrante del equipo que NO haya visto\n"
            "data/train.csv, siguiendo docs/instrucciones_test.md.\n"
            "Este programa no lo genera a proposito: un conjunto de prueba\n"
            "escrito por quien hizo el de entrenamiento mide el parecido entre\n"
            "ambos, no lo que el modelo hara con frases nuevas.\n"
        )

    tabla = pd.read_csv(RUTA_TEST)
    faltantes = {"texto", "intencion"} - set(tabla.columns)
    if faltantes:
        raise SystemExit(f"test.csv no tiene las columnas {faltantes}")
    return tabla


def modelos_a_evaluar() -> dict[str, Path]:
    """Los dos candidatos guardados en la Fase 4, mas el elegido como respaldo."""
    if DIR_COMPARACION.exists():
        rutas = {ruta.stem: ruta for ruta in sorted(DIR_COMPARACION.glob("*.joblib"))}
        if rutas:
            return rutas
    return {"modelo_elegido": RUTA_PIPELINE}


def evaluar_modelo(
    nombre: str, ruta: Path, textos: list[str], reales: list[str]
) -> ResultadoEvaluacion:
    """Calcula todas las metricas de un modelo sobre el conjunto de prueba."""
    pipeline = joblib.load(ruta)
    predichas = [str(p) for p in pipeline.predict(textos)]
    probabilidades = pipeline.predict_proba(textos).max(axis=1)

    precision, recall, f1, _ = precision_recall_fscore_support(
        reales, predichas, average="macro", zero_division=0
    )

    fallos = pd.DataFrame(
        {
            "texto": textos,
            "real": reales,
            "predicho": predichas,
            "probabilidad": np.round(probabilidades, 3),
        }
    )
    fallos = fallos[fallos.real != fallos.predicho].sort_values(
        "probabilidad", ascending=False
    )

    confusiones = (
        fallos.groupby(["real", "predicho"]).size().sort_values(ascending=False)
    )
    pares = [(real, predicho, int(n)) for (real, predicho), n in confusiones.items()]

    return ResultadoEvaluacion(
        nombre=nombre,
        accuracy=float(accuracy_score(reales, predichas)),
        precision=float(precision),
        recall=float(recall),
        f1_macro=float(f1),
        reporte=classification_report(reales, predichas, zero_division=0),
        errores=fallos,
        confusiones=pares,
    )


def dibujar_matriz(
    nombre: str, ruta: Path, textos: list[str], reales: list[str], etiquetas: list[str]
) -> Path:
    """Guarda la matriz de confusion de un modelo como PNG."""
    pipeline = joblib.load(ruta)
    predichas = pipeline.predict(textos)
    matriz = confusion_matrix(reales, predichas, labels=etiquetas)

    figura, eje = plt.subplots(figsize=(10, 9))
    ConfusionMatrixDisplay(matriz, display_labels=etiquetas).plot(
        ax=eje, cmap="Blues", colorbar=False, xticks_rotation=90, values_format="d"
    )
    eje.set_title(f"Matriz de confusion - {nombre}\n(filas: intencion real, columnas: predicha)")
    eje.set_xlabel("Prediccion")
    eje.set_ylabel("Intencion real")
    figura.tight_layout()

    DIR_FIGURAS.mkdir(parents=True, exist_ok=True)
    salida = DIR_FIGURAS / f"matriz_confusion_{nombre}.png"
    figura.savefig(salida, dpi=150)
    plt.close(figura)
    return salida


def contrastar_hipotesis(confusiones: list[tuple[str, str, int]]) -> None:
    """Compara las confusiones observadas con las que se predijeron antes de entrenar."""
    observadas = {(real, predicho): n for real, predicho, n in confusiones}
    print("Hipotesis de confusion (docs/diseno_conversacional.md seccion 7)")
    print("Escritas ANTES de entrenar. Confirmada = ocurrio en alguna direccion.")
    print()
    for a, b in HIPOTESIS:
        veces = observadas.get((a, b), 0) + observadas.get((b, a), 0)
        estado = f"confirmada ({veces})" if veces else "no ocurrio"
        print(f"  {a:16} <-> {b:16} {estado}")

    inesperadas = [
        (real, predicho, n)
        for real, predicho, n in confusiones
        if (real, predicho) not in {(a, b) for a, b in HIPOTESIS}
        and (predicho, real) not in {(a, b) for a, b in HIPOTESIS}
    ]
    if inesperadas:
        print()
        print("  Confusiones que no se habian previsto:")
        for real, predicho, n in inesperadas[:5]:
            print(f"    {real} -> {predicho} ({n})")


def evaluar() -> dict:
    """Ejecuta la evaluacion final completa."""
    print("=" * 74)
    print("CompuGuia - Fase 7: evaluacion final sobre data/test.csv")
    print("=" * 74)
    print("Este archivo se abre una sola vez, cuando ya no queda nada que decidir.")
    print()

    prueba = cargar_prueba()
    textos = prueba["texto"].astype(str).tolist()
    reales = [str(i) for i in prueba["intencion"]]

    conteo = pd.Series(reales).value_counts()
    print(f"Conjunto de prueba: {len(textos)} frases, {conteo.size} intenciones")
    print(f"  frases por intencion: minimo {conteo.min()}, maximo {conteo.max()}")
    print()

    metadata = {}
    if RUTA_METADATA.exists():
        metadata = json.loads(RUTA_METADATA.read_text(encoding="utf-8"))
    elegido = metadata.get("modelo_elegido", "")
    etiquetas = metadata.get("intenciones") or sorted(set(reales))

    resultados = []
    for nombre, ruta in modelos_a_evaluar().items():
        resultado = evaluar_modelo(nombre, ruta, textos, reales)
        resultados.append(resultado)
        marca = "  <- modelo elegido en la Fase 4" if nombre == elegido else ""
        print("-" * 74)
        print(f"{nombre}{marca}")
        print("-" * 74)
        print(f"  accuracy   {resultado.accuracy:.4f}")
        print(f"  precision  {resultado.precision:.4f}  (macro)")
        print(f"  recall     {resultado.recall:.4f}  (macro)")
        print(f"  F1 macro   {resultado.f1_macro:.4f}")
        print()
        figura = dibujar_matriz(nombre, ruta, textos, reales, etiquetas)
        print(f"  matriz de confusion: {figura}")
        print()

    principal = next(
        (r for r in resultados if r.nombre == elegido), resultados[0]
    )

    print("=" * 74)
    print(f"Reporte por intencion - {principal.nombre}")
    print("=" * 74)
    print(principal.reporte)

    print("=" * 74)
    print(f"Errores: {len(principal.errores)} de {len(textos)} frases")
    print("=" * 74)
    if len(principal.errores):
        print("Los diez errores mas seguros (los mas interesantes de analizar):")
        print()
        with pd.option_context("display.max_colwidth", 46, "display.width", 120):
            print(principal.errores.head(10).to_string(index=False))
        print()
    contrastar_hipotesis(principal.confusiones)
    print()

    DIR_EVIDENCIA.mkdir(parents=True, exist_ok=True)
    ruta_errores = DIR_EVIDENCIA / "errores_test.csv"
    principal.errores.to_csv(ruta_errores, index=False, encoding="utf-8")
    print(f"Lista completa de errores: {ruta_errores}")

    resumen = {
        "frases_de_prueba": len(textos),
        "modelo_elegido": elegido,
        "modelos": {
            r.nombre: {
                "accuracy": round(r.accuracy, 4),
                "precision_macro": round(r.precision, 4),
                "recall_macro": round(r.recall, 4),
                "f1_macro": round(r.f1_macro, 4),
                "errores": int(len(r.errores)),
            }
            for r in resultados
        },
    }
    ruta_resumen = DIR_EVIDENCIA / "resultados_test.json"
    ruta_resumen.write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Resumen en JSON: {ruta_resumen}")
    print()
    print("Evaluacion terminada. No se vuelve a tocar test.csv.")
    return resumen


if __name__ == "__main__":
    sys.exit(0 if evaluar() else 0)
