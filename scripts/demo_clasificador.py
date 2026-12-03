"""Demostracion del clasificador entrenado sobre frases que no estan en train.

Sirve como evidencia de que el modelo guardado funciona y de que las banderas
de baja confianza y ambiguedad se activan cuando deben. Las frases se eligieron
a mano y se comprueba que ninguna aparezca en train.csv, para que la
demostracion no sea un examen con las respuestas delante.

Uso:
    python scripts/demo_clasificador.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import RUTA_TRAIN  # noqa: E402
from src.modelo.clasificador import Clasificador  # noqa: E402
from src.nlp.preprocesamiento import normalizar  # noqa: E402

FRASES = [
    "¿qué es exactamente la memoria RAM?",
    "¿para qué me sirve una tarjeta grafica?",
    "explicame como trabaja el procesador por dentro",
    "¿en que se distinguen el hardware y el software?",
    "cuentame algo sorprendente de la computacion cuantica",
    "¿quien construyo la primera computadora electronica?",
    "¿cuantas clases de memoria hay?",
    "que tal, buenas tardes",
    "muchas gracias, me quedo claro",
    "¿tu eres ChatGPT?",
    "¿de que temas puedes platicar?",
    "empecemos de nuevo por favor",
    "¿cuanto cuesta un disco duro de 2 TB?",
    "komo funciona el procesadr",
    "¿y la GPU?",
]


def main() -> None:
    clasificador = Clasificador()
    entrenamiento = {
        normalizar(t) for t in pd.read_csv(RUTA_TRAIN)["texto"].astype(str)
    }

    print(f"Modelo: {clasificador.nombre_modelo}")
    print(f"Umbral tau = {clasificador.umbral:.2f}   "
          f"margen de ambiguedad = {clasificador.margen_ambiguedad:.2f}")
    print()
    print(f"{'frase':46} {'intencion':16} {'p1':>6} {'p2':>6} {'margen':>7}  banderas")
    print("-" * 98)

    for frase in FRASES:
        if normalizar(frase) in entrenamiento:
            raise SystemExit(f"La frase {frase!r} si esta en train.csv; cambiala.")
        prediccion = clasificador.clasificar(frase)
        banderas = []
        if prediccion.baja_confianza:
            banderas.append("baja_confianza")
        if prediccion.ambigua:
            banderas.append("ambigua")
        print(
            f"{frase[:46]:46} {prediccion.intencion:16} "
            f"{prediccion.probabilidad:6.3f} {prediccion.probabilidad_segunda:6.3f} "
            f"{prediccion.margen:7.3f}  {', '.join(banderas) or '-'}"
        )

    print()
    print("Ninguna de estas frases aparece en train.csv (se verifica normalizada).")


if __name__ == "__main__":
    main()
