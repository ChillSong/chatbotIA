"""Matriz de confusion y reporte por intencion, en validacion cruzada (Fase 8).

Esta figura NO usa `data/test.csv`. Las predicciones salen de
`cross_val_predict` sobre `data/train.csv`: cada frase la predice un modelo
que no la vio durante su entrenamiento, asi que la matriz es honesta y sirve
para analizar errores sin gastar el conjunto de prueba.

Genera:
    docs/figuras/matriz_confusion_cv.png
    docs/evidencia/reporte_cv.txt

Uso:
    python scripts/figura_matriz_cv.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import (  # noqa: E402
    DIR_DOCS,
    DIR_FIGURAS,
    RANDOM_STATE,
    RUTA_PIPELINE,
)
from src.modelo.entrenar import cargar_entrenamiento  # noqa: E402

DIR_EVIDENCIA = DIR_DOCS / "evidencia"


def dibujar(matriz: np.ndarray, clases: list[str], salida: Path) -> None:
    figura, eje = plt.subplots(figsize=(9.5, 8.5))
    imagen = eje.imshow(matriz, cmap="Blues")
    eje.set_xticks(range(len(clases)), clases, rotation=60, ha="right", fontsize=8)
    eje.set_yticks(range(len(clases)), clases, fontsize=8)
    eje.set_xlabel("Intencion predicha")
    eje.set_ylabel("Intencion real")
    eje.set_title(
        "Matriz de confusion en validacion cruzada (5 particiones sobre train)",
        fontsize=11,
    )
    limite = matriz.max() / 2
    for i in range(len(clases)):
        for j in range(len(clases)):
            if matriz[i, j]:
                eje.text(
                    j,
                    i,
                    int(matriz[i, j]),
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="white" if matriz[i, j] > limite else "black",
                )
    figura.colorbar(imagen, fraction=0.046, pad=0.04)
    figura.tight_layout()
    salida.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(salida, dpi=150)
    plt.close(figura)


def principal() -> None:
    textos, etiquetas = cargar_entrenamiento()
    pipeline = joblib.load(RUTA_PIPELINE)
    particiones = StratifiedKFold(
        n_splits=5, shuffle=True, random_state=RANDOM_STATE
    )
    predichas = cross_val_predict(pipeline, textos, etiquetas, cv=particiones)

    clases = sorted(set(etiquetas))
    matriz = confusion_matrix(etiquetas, predichas, labels=clases)
    salida_figura = DIR_FIGURAS / "matriz_confusion_cv.png"
    dibujar(matriz, clases, salida_figura)

    reporte = classification_report(
        etiquetas, predichas, labels=clases, digits=3, zero_division=0
    )
    confusiones = [
        (matriz[i, j], clases[i], clases[j])
        for i in range(len(clases))
        for j in range(len(clases))
        if i != j and matriz[i, j]
    ]
    confusiones.sort(reverse=True)

    lineas = [
        "Reporte por intencion en validacion cruzada (5 particiones sobre train).",
        "No se uso data/test.csv para generar este archivo.",
        "",
        reporte,
        "",
        "Confusiones mas frecuentes (real -> predicha):",
    ]
    lineas += [f"  {n:>3}  {real} -> {pred}" for n, real, pred in confusiones[:10]]
    texto = "\n".join(lineas)

    DIR_EVIDENCIA.mkdir(parents=True, exist_ok=True)
    salida_reporte = DIR_EVIDENCIA / "reporte_cv.txt"
    salida_reporte.write_text(texto + "\n", encoding="utf-8")

    print(texto)
    print(f"\nFigura: {salida_figura}\nReporte: {salida_reporte}")


if __name__ == "__main__":
    principal()
