"""Genera la evidencia visual de la Fase 4 (entrenamiento).

Produce tres clases de archivo, todas a partir de lo que ya quedo guardado en
`modelos/metadata.json` y del pipeline entrenado. No reentrena nada, asi que
puede ejecutarse tantas veces como se quiera y da siempre lo mismo.

    docs/figuras/comparacion_modelos.png   barras con F1 macro y accuracy de CV
    docs/figuras/curva_umbral.png          F1 macro en funcion del umbral tau
    docs/evidencia/captura_*.png           la salida de consola, como imagen

Las "capturas" son imagenes de texto generadas con matplotlib, no fotografias
de la pantalla: dicen exactamente lo mismo que la terminal pero con tipografia
monoespaciada legible y sin depender de la ventana de nadie.

Uso:
    python scripts/evidencia_entrenamiento.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: solo escribe archivos
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import DIR_DOCS, DIR_FIGURAS, RUTA_METADATA  # noqa: E402

DIR_EVIDENCIA = DIR_DOCS / "evidencia"

# Paleta sobria: un color por modelo, suficiente contraste en impresion a gris.
COLOR_A = "#2f6f9f"
COLOR_B = "#c8762a"
COLOR_UMBRAL = "#2f6f9f"
COLOR_ELEGIDO = "#b03030"


def cargar_metadata() -> dict:
    if not RUTA_METADATA.exists():
        raise SystemExit(
            f"No existe {RUTA_METADATA}. Ejecuta primero `python -m src.modelo.entrenar`."
        )
    return json.loads(RUTA_METADATA.read_text(encoding="utf-8"))


def grafica_comparacion(metadata: dict) -> Path:
    """Barras de F1 macro y accuracy con su desviacion como barra de error.

    La barra de error es lo importante de esta figura: si los intervalos se
    solapan, la diferencia entre los dos modelos no es concluyente, que es
    justo lo que pasa aqui y lo que justifica desempatar por log-loss.
    """
    modelos = metadata["modelos_comparados"]
    nombres = [m["nombre"].replace("_", "\n") for m in modelos]
    f1 = [m["f1_macro_cv"]["media"] for m in modelos]
    f1_error = [m["f1_macro_cv"]["desviacion"] for m in modelos]
    acc = [m["accuracy_cv"]["media"] for m in modelos]
    acc_error = [m["accuracy_cv"]["desviacion"] for m in modelos]

    posiciones = range(len(modelos))
    ancho = 0.35
    figura, eje = plt.subplots(figsize=(8, 5))
    eje.bar(
        [p - ancho / 2 for p in posiciones], f1, ancho,
        yerr=f1_error, capsize=5, color=COLOR_A, label="F1 macro",
    )
    eje.bar(
        [p + ancho / 2 for p in posiciones], acc, ancho,
        yerr=acc_error, capsize=5, color=COLOR_B, label="Accuracy",
    )
    for posicion, valor in zip(posiciones, f1):
        eje.text(posicion - ancho / 2, valor + 0.03, f"{valor:.3f}", ha="center", fontsize=9)
    for posicion, valor in zip(posiciones, acc):
        eje.text(posicion + ancho / 2, valor + 0.03, f"{valor:.3f}", ha="center", fontsize=9)

    eje.set_xticks(list(posiciones))
    eje.set_xticklabels(nombres)
    eje.set_ylim(0, 1.0)
    eje.set_ylabel("Media en validacion cruzada (5 particiones)")
    eje.set_title(
        "Comparacion de los dos clasificadores\n"
        f"Elegido: {metadata['modelo_elegido']} (log-loss menor)",
        fontsize=11,
    )
    eje.legend(loc="lower right")
    eje.grid(axis="y", alpha=0.3)
    figura.tight_layout()

    DIR_FIGURAS.mkdir(parents=True, exist_ok=True)
    salida = DIR_FIGURAS / "comparacion_modelos.png"
    figura.savefig(salida, dpi=150)
    plt.close(figura)
    return salida


def grafica_umbral(metadata: dict) -> Path:
    """Curva del F1 macro simulado frente al umbral de confianza tau."""
    curva = metadata["curva_umbral"]
    taus = [float(t) for t in curva]
    valores = [curva[t] for t in curva]
    tau_elegido = metadata["umbral_confianza"]

    figura, eje = plt.subplots(figsize=(8, 5))
    eje.plot(taus, valores, marker="o", color=COLOR_UMBRAL, label="F1 macro simulado")
    eje.axvline(
        tau_elegido, color=COLOR_ELEGIDO, linestyle="--",
        label=f"tau elegido = {tau_elegido:.2f}",
    )
    eje.set_xlabel("Umbral de confianza tau")
    eje.set_ylabel("F1 macro (pedir aclaracion cuenta como no acertar)")
    eje.set_title(
        "Eleccion del umbral de confianza\n"
        "Probabilidades de cross_val_predict sobre train, nunca sobre test",
        fontsize=11,
    )
    eje.grid(alpha=0.3)
    eje.legend()
    figura.tight_layout()

    DIR_FIGURAS.mkdir(parents=True, exist_ok=True)
    salida = DIR_FIGURAS / "curva_umbral.png"
    figura.savefig(salida, dpi=150)
    plt.close(figura)
    return salida


def captura_de_texto(texto: str, salida: Path, titulo: str) -> Path:
    """Dibuja un bloque de texto como si fuera una terminal, y lo guarda en PNG."""
    lineas = texto.rstrip("\n").split("\n")
    ancho_max = max(len(linea) for linea in lineas)
    # 0.085 pulgadas por caracter y 0.142 por linea mantienen la tipografia
    # legible sin recortar lineas largas.
    figura = plt.figure(figsize=(max(8.0, ancho_max * 0.085), 0.55 + len(lineas) * 0.142))
    figura.patch.set_facecolor("#1d1f21")
    eje = figura.add_axes([0, 0, 1, 1])
    eje.set_facecolor("#1d1f21")
    eje.axis("off")
    eje.text(
        0.012, 0.985, f"$ {titulo}", color="#8fd48f", family="monospace",
        fontsize=9, va="top", ha="left",
    )
    eje.text(
        0.012, 0.955 - 0.012, "\n".join(lineas), color="#e8e8e8", family="monospace",
        fontsize=9, va="top", ha="left", linespacing=1.35,
    )

    salida.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(salida, dpi=150, facecolor=figura.get_facecolor())
    plt.close(figura)
    return salida


def resumen_metadata(metadata: dict) -> str:
    """Extracto legible de metadata.json, sin la curva completa del umbral."""
    recortada = {k: v for k, v in metadata.items() if k != "curva_umbral"}
    return json.dumps(recortada, indent=2, ensure_ascii=False)


def main() -> None:
    metadata = cargar_metadata()
    generados = [grafica_comparacion(metadata), grafica_umbral(metadata)]

    registro = DIR_EVIDENCIA / "entrenamiento.txt"
    if registro.exists():
        generados.append(
            captura_de_texto(
                registro.read_text(encoding="utf-8"),
                DIR_EVIDENCIA / "captura_entrenamiento.png",
                "python -m src.modelo.entrenar",
            )
        )

    ejemplos = DIR_EVIDENCIA / "clasificacion_ejemplos.txt"
    if ejemplos.exists():
        generados.append(
            captura_de_texto(
                ejemplos.read_text(encoding="utf-8"),
                DIR_EVIDENCIA / "captura_clasificacion.png",
                "python scripts/demo_clasificador.py",
            )
        )

    dialogo = DIR_EVIDENCIA / "dialogo_ejemplos.txt"
    if dialogo.exists():
        generados.append(
            captura_de_texto(
                dialogo.read_text(encoding="utf-8"),
                DIR_EVIDENCIA / "captura_dialogo.png",
                "python scripts/demo_dialogo.py",
            )
        )

    consola = DIR_EVIDENCIA / "consola_ejemplos.txt"
    if consola.exists():
        generados.append(
            captura_de_texto(
                consola.read_text(encoding="utf-8"),
                DIR_EVIDENCIA / "captura_consola.png",
                "python cli.py --debug",
            )
        )

    generados.append(
        captura_de_texto(
            resumen_metadata(metadata),
            DIR_EVIDENCIA / "captura_metadata.png",
            "cat modelos/metadata.json   # sin la curva del umbral",
        )
    )

    for ruta in generados:
        print(f"generado: {ruta}")


if __name__ == "__main__":
    main()
