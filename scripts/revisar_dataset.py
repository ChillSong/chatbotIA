"""Revisa la calidad de data/train.csv.

Comprueba cinco cosas y devuelve codigo de salida distinto de cero si alguna
falla, para poder usarlo tambien como verificacion automatica:

1. Formato: columnas correctas, sin celdas vacias.
2. Etiquetas: que sean exactamente las 16 intenciones esperadas.
3. Duplicados exactos y casi-duplicados (texto muy parecido).
4. Distribucion por intencion: cuantas frases tiene cada una.
5. Distribucion de TEMAS dentro de cada intencion. Esta es la mas
   importante y la mas facil de pasar por alto: si todas las frases de
   `historia` hablaran del ENIAC, el modelo aprenderia el atajo falso
   "ENIAC = historia" y fallaria con "¿quien invento el mouse?". El script
   mide concentracion de temas y avisa.

Uso:
    python scripts/revisar_dataset.py
    python scripts/revisar_dataset.py --umbral-similitud 0.90

NO abre data/test.csv. Ver la regla 1 del proyecto.
"""

import argparse
import difflib
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Permite ejecutar el script directamente (python scripts/revisar_dataset.py)
# ademas de como modulo, agregando la raiz del proyecto al path de importacion.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src.config import RUTA_TRAIN  # noqa: E402
from src.conocimiento.detector_temas import DetectorTemas  # noqa: E402
from src.nlp.preprocesamiento import normalizar, tokenizar  # noqa: E402

INTENCIONES_ESPERADAS = {
    "saludo", "despedida", "agradecimiento", "definicion", "funcionamiento",
    "tipos", "ejemplos", "diferencias", "historia", "utilidad",
    "dato_curioso", "actualidad", "capacidades", "sobre_el_bot",
    "reiniciar", "fuera_dominio",
}

# Intenciones que, por su naturaleza, NO necesitan variedad de temas: un saludo
# o un reinicio no habla de ningun tema del dominio.
INTENCIONES_SIN_TEMA = {
    "saludo", "despedida", "agradecimiento", "capacidades", "sobre_el_bot",
    "reiniciar", "fuera_dominio",
}

MINIMO_POR_INTENCION = 20
META_POR_INTENCION = 25
# Si mas de este porcentaje de las frases con tema de una intencion de
# contenido apuntan al mismo tema, hay riesgo de atajo falso.
MAXIMA_CONCENTRACION_TEMA = 0.35

# Para que dos frases con etiqueta distinta cuenten como contradictorias deben
# parecerse en LAS DOS medidas. Comparar solo caracteres da falsos positivos:
# "como funciona internet" y "como nacio internet" comparten el 88 % de sus
# caracteres, pero difieren justo en la palabra que decide la intencion. La
# similitud de tokens significativos (sin palabras vacias) mide eso.
UMBRAL_SIMILITUD_TOKENS = 0.80

VERDE, AMARILLO, ROJO, FIN = "\033[92m", "\033[93m", "\033[91m", "\033[0m"


def similitud_tokens(texto_a: str, texto_b: str) -> float:
    """Indice de Jaccard entre los tokens significativos de dos frases.

    Jaccard = |interseccion| / |union|. Vale 1 si las dos frases usan
    exactamente las mismas palabras de contenido y 0 si no comparten ninguna.
    Se calcula sobre tokens sin palabras vacias, asi que "¿que es la RAM?" y
    "¿para que sirve la RAM?" dan un valor bajo: comparten "que" y "ram", pero
    "sirve" y "para" solo estan en la segunda.
    """
    a, b = set(tokenizar(texto_a)), set(tokenizar(texto_b))
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def titulo(texto: str) -> None:
    print(f"\n{'=' * 72}\n{texto}\n{'=' * 72}")


def ok(texto: str) -> None:
    print(f"{VERDE}  OK  {FIN} {texto}")


def aviso(texto: str) -> None:
    print(f"{AMARILLO} AVISO{FIN} {texto}")


def error(texto: str) -> None:
    print(f"{ROJO} ERROR{FIN} {texto}")


def revisar_formato(datos: pd.DataFrame) -> list[str]:
    titulo("1. Formato")
    problemas = []

    columnas = list(datos.columns)
    if columnas != ["texto", "intencion"]:
        problemas.append(f"Las columnas deben ser ['texto','intencion'], son {columnas}")
        error(problemas[-1])
    else:
        ok("Columnas correctas: texto, intencion")

    vacias = datos[datos.texto.isna() | (datos.texto.astype(str).str.strip() == "")]
    if len(vacias):
        problemas.append(f"{len(vacias)} fila(s) con texto vacio")
        error(problemas[-1])
    else:
        ok("Ninguna fila con texto vacio")

    print(f"       Total de frases: {len(datos)}")
    return problemas


def revisar_etiquetas(datos: pd.DataFrame) -> list[str]:
    titulo("2. Etiquetas")
    problemas = []
    presentes = set(datos.intencion.unique())

    faltantes = INTENCIONES_ESPERADAS - presentes
    sobrantes = presentes - INTENCIONES_ESPERADAS

    if faltantes:
        problemas.append(f"Intenciones sin ninguna frase: {sorted(faltantes)}")
        error(problemas[-1])
    if sobrantes:
        problemas.append(f"Etiquetas no reconocidas: {sorted(sobrantes)}")
        error(problemas[-1])
    if not faltantes and not sobrantes:
        ok(f"Las {len(INTENCIONES_ESPERADAS)} intenciones esperadas, sin etiquetas extra")

    return problemas


def revisar_duplicados(datos: pd.DataFrame, umbral: float) -> list[str]:
    titulo("3. Duplicados y casi-duplicados")
    problemas = []

    normalizados = datos.texto.astype(str).map(normalizar)

    # --- Duplicados exactos tras normalizar ---
    # Importante hacerlo sobre el texto normalizado: "¿Que es la RAM?" y
    # "que es la ram" son la misma frase para el modelo, aunque difieran como
    # cadenas.
    conteo = Counter(normalizados)
    exactos = {t: n for t, n in conteo.items() if n > 1}
    if exactos:
        problemas.append(f"{len(exactos)} frase(s) duplicada(s) tras normalizar")
        error(problemas[-1])
        for texto, n in sorted(exactos.items(), key=lambda x: -x[1]):
            etiquetas = sorted(set(datos.intencion[normalizados == texto]))
            print(f"       x{n}  {texto!r}  -> {etiquetas}")
    else:
        ok("Sin duplicados exactos (comparando texto normalizado)")

    # --- Casi-duplicados ---
    # difflib.SequenceMatcher da una razon de similitud entre 0 y 1. Se
    # comparan todos los pares (400 frases = 79 800 pares, instantaneo).
    # Se distinguen dos casos muy distintos:
    #   - Mismo par de etiquetas: redundancia, resta variedad pero no engaña.
    #   - Etiquetas distintas: frases casi iguales con etiqueta distinta. Esto
    #     es lo grave: le enseña al modelo señales contradictorias.
    textos = list(normalizados)
    etiquetas = list(datos.intencion)
    misma_etiqueta, contradictorios, frontera = [], [], []

    for i in range(len(textos)):
        for j in range(i + 1, len(textos)):
            if abs(len(textos[i]) - len(textos[j])) > 15:
                continue  # atajo: muy distintas de largo, no pueden ser similares
            razon = difflib.SequenceMatcher(None, textos[i], textos[j]).ratio()
            if razon < umbral:
                continue
            jaccard = similitud_tokens(textos[i], textos[j])
            registro = (razon, jaccard, textos[i], etiquetas[i], textos[j], etiquetas[j])
            if etiquetas[i] == etiquetas[j]:
                misma_etiqueta.append(registro)
            elif jaccard >= UMBRAL_SIMILITUD_TOKENS:
                # Se parecen en caracteres Y en palabras de contenido, pero
                # llevan etiqueta distinta: es una contradiccion real.
                contradictorios.append(registro)
            else:
                # Se parecen en caracteres pero NO en las palabras decisivas.
                # Son los pares de frontera entre clases: utiles, no errores.
                frontera.append(registro)

    if contradictorios:
        problemas.append(
            f"{len(contradictorios)} par(es) contradictorios: casi identicos en "
            "caracteres Y en palabras de contenido, con etiqueta distinta"
        )
        error(problemas[-1])
        for razon, jac, t1, e1, t2, e2 in sorted(contradictorios, reverse=True)[:15]:
            print(f"       car={razon:.2f} tok={jac:.2f}  {t1!r} [{e1}]")
            print(f"                        {t2!r} [{e2}]")
    else:
        ok("Sin pares contradictorios (parecidos en caracteres y en palabras)")

    if frontera:
        print(
            f"\n       {len(frontera)} par(es) de FRONTERA: parecidos en caracteres\n"
            "       pero distintos en las palabras que deciden la intencion.\n"
            "       Son deseables: enseñan al modelo donde esta el limite entre\n"
            "       dos clases. Los n-gramas de palabras los separan; los de\n"
            "       caracteres por si solos no podrian.\n"
        )
        for razon, jac, t1, e1, t2, e2 in sorted(frontera, reverse=True)[:10]:
            print(f"       car={razon:.2f} tok={jac:.2f}  {t1!r} [{e1}]  vs  {t2!r} [{e2}]")

    if misma_etiqueta:
        aviso(
            f"{len(misma_etiqueta)} par(es) muy parecidos con la MISMA etiqueta. "
            "No es un error, pero aportan poca variedad:"
        )
        for razon, _jac, t1, e1, t2, _e2 in sorted(misma_etiqueta, reverse=True)[:10]:
            print(f"       {razon:.2f}  [{e1}]  {t1!r}  ~  {t2!r}")
    else:
        ok(f"Sin pares redundantes dentro de la misma etiqueta (umbral {umbral})")

    return problemas


def revisar_distribucion(datos: pd.DataFrame) -> list[str]:
    titulo("4. Distribucion por intencion")
    problemas = []
    conteo = datos.intencion.value_counts()

    for intencion in sorted(INTENCIONES_ESPERADAS):
        n = int(conteo.get(intencion, 0))
        barra = "#" * n
        marca = " "
        if n < MINIMO_POR_INTENCION:
            marca = "!"
            problemas.append(f"{intencion} tiene {n} frases, el minimo es {MINIMO_POR_INTENCION}")
        elif n < META_POR_INTENCION:
            marca = "~"
        print(f"  {marca} {intencion:<16} {n:>3}  {barra}")

    if problemas:
        for p in problemas:
            error(p)
    else:
        ok(f"Todas las intenciones llegan al minimo de {MINIMO_POR_INTENCION}")

    desequilibrio = int(conteo.max()) - int(conteo.min())
    print(f"\n       Minimo {int(conteo.min())}, maximo {int(conteo.max())}, diferencia {desequilibrio}")
    if desequilibrio > 10:
        aviso("Diferencia mayor a 10 frases entre la clase mas y la menos poblada")
    else:
        ok("Clases razonablemente balanceadas")

    return problemas


def revisar_temas(datos: pd.DataFrame) -> list[str]:
    titulo("5. Variedad de temas dentro de cada intencion")
    print(
        "  Objetivo: que ninguna intencion de contenido aprenda un tema como atajo.\n"
        "  'sin tema' son frases que dependen del contexto ('¿y como funciona?'):\n"
        "  tener varias es BUENO, entrenan las reglas de elipsis del gestor.\n"
    )
    problemas = []
    detector = DetectorTemas()

    temas_por_intencion: dict[str, Counter] = defaultdict(Counter)
    sin_tema: Counter = Counter()

    for texto, intencion in zip(datos.texto, datos.intencion):
        ids = detector.ids(str(texto))
        if ids:
            for id_tema in ids:
                temas_por_intencion[intencion][id_tema] += 1
        else:
            sin_tema[intencion] += 1

    for intencion in sorted(INTENCIONES_ESPERADAS):
        total = int((datos.intencion == intencion).sum())
        conteo_temas = temas_por_intencion[intencion]
        n_sin = sin_tema[intencion]
        n_con = total - n_sin

        print(f"  {intencion}  ({total} frases: {n_con} con tema, {n_sin} sin tema)")
        print(f"      temas distintos: {len(conteo_temas)}")
        if conteo_temas:
            top = ", ".join(f"{t}:{n}" for t, n in conteo_temas.most_common(5))
            print(f"      mas frecuentes: {top}")

        if intencion in INTENCIONES_SIN_TEMA:
            print("      (intencion social o fuera de dominio: no necesita variedad)")
            print()
            continue

        if n_con == 0:
            problemas.append(f"{intencion}: ninguna frase menciona un tema")
            error(problemas[-1])
        else:
            tema_top, n_top = conteo_temas.most_common(1)[0]
            concentracion = n_top / n_con
            if concentracion > MAXIMA_CONCENTRACION_TEMA:
                problemas.append(
                    f"{intencion}: {concentracion:.0%} de sus frases con tema hablan de "
                    f"'{tema_top}'. Riesgo de atajo falso."
                )
                aviso(problemas[-1])
            else:
                print(
                    f"      concentracion maxima: {concentracion:.0%} en '{tema_top}'"
                    f"  (limite {MAXIMA_CONCENTRACION_TEMA:.0%})"
                )
        if n_sin == 0:
            aviso(
                f"      {intencion} no tiene ninguna frase sin tema. Agregar 1 o 2 "
                "('¿y eso?') entrena mejor las reglas de contexto."
            )
        print()

    # Cobertura global: que todos los temas aparezcan en alguna frase
    todos = Counter()
    for conteo_temas in temas_por_intencion.values():
        todos.update(conteo_temas)
    nunca = [t for t in detector.temas if t not in todos]
    print(f"  Temas cubiertos por el dataset: {len(todos)} de {len(detector.temas)}")
    if nunca:
        aviso(f"Temas que nunca aparecen en train.csv: {sorted(nunca)}")
    else:
        ok("Todos los temas del dominio aparecen al menos una vez")

    return problemas


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument(
        "--umbral-similitud",
        type=float,
        default=0.85,
        help="A partir de que similitud (0 a 1) dos frases se consideran casi "
        "duplicadas. Por omision 0.85.",
    )
    argumentos = analizador.parse_args()

    if not RUTA_TRAIN.exists():
        error(f"No existe {RUTA_TRAIN}")
        return 1

    datos = pd.read_csv(RUTA_TRAIN)

    problemas: list[str] = []
    problemas += revisar_formato(datos)
    problemas += revisar_etiquetas(datos)
    problemas += revisar_duplicados(datos, argumentos.umbral_similitud)
    problemas += revisar_distribucion(datos)
    problemas += revisar_temas(datos)

    titulo("Resumen")
    if problemas:
        error(f"{len(problemas)} punto(s) a revisar:")
        for p in problemas:
            print(f"       - {p}")
        return 1

    ok("El dataset pasa todas las revisiones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
