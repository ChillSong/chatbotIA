"""Exporta data/train.csv a un Excel para revisarlo en equipo.

La fuente de verdad del proyecto es SIEMPRE `data/train.csv`: es lo que lee
pandas al entrenar. Este Excel es una comodidad para que el equipo revise y
comente las frases en una hoja de calculo, no un formato de trabajo.

Genera `data/train.xlsx` con tres hojas:

- `frases`: las 400 frases con su intencion, los temas que detecta el detector
  y una columna vacia de observaciones para anotar a mano.
- `por_intencion`: cuantas frases tiene cada intencion y su variedad de temas.
- `instrucciones`: como devolver los cambios al CSV.

Si alguien edita el Excel, hay que volver a pasar los cambios al CSV con
`--importar`, y despues correr `python scripts/revisar_dataset.py`.

Uso:
    python scripts/exportar_excel.py              # CSV -> Excel
    python scripts/exportar_excel.py --importar   # Excel -> CSV
"""

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src.config import DIR_DATOS, RUTA_TRAIN  # noqa: E402
from src.conocimiento.detector_temas import DetectorTemas  # noqa: E402

RUTA_EXCEL = DIR_DATOS / "train.xlsx"

INTENCIONES_SIN_TEMA = {
    "saludo", "despedida", "agradecimiento", "capacidades", "sobre_el_bot",
    "reiniciar", "fuera_dominio",
}

INSTRUCCIONES = [
    ("LA FUENTE DE VERDAD ES data/train.csv", ""),
    ("", ""),
    ("Este Excel es solo para revisar comodamente.", ""),
    ("El entrenamiento lee el CSV, nunca este archivo.", ""),
    ("", ""),
    ("Si editas la hoja 'frases':", ""),
    ("1. Cambia solo las columnas 'texto' e 'intencion'.", ""),
    ("   Las columnas 'temas_detectados' y 'bloques' se recalculan solas.", ""),
    ("2. Guarda el archivo.", ""),
    ("3. Pasa los cambios al CSV:", "python scripts/exportar_excel.py --importar"),
    ("4. Revisa que el dataset siga sano:", "python scripts/revisar_dataset.py"),
    ("5. Corre las pruebas:", "pytest -q"),
    ("", ""),
    ("Que vigilar al revisar:", ""),
    ("- Que la intencion sea la correcta segun docs/diseno_conversacional.md", ""),
    ("- Que los temas esten repartidos dentro de cada intencion", ""),
    ("- Que haya frases sin tema ('y eso que es', 'por ejemplo')", ""),
    ("- Que haya variedad de registro y algunas erratas realistas", ""),
    ("", ""),
    ("NO toques data/test.csv desde aqui ni desde ningun lado.", ""),
]


def exportar() -> int:
    datos = pd.read_csv(RUTA_TRAIN)
    detector = DetectorTemas()

    filas = []
    for numero, (texto, intencion) in enumerate(
        zip(datos.texto, datos.intencion), start=2
    ):
        detectados = detector.detectar(str(texto))
        filas.append(
            {
                "linea_csv": numero,
                "texto": texto,
                "intencion": intencion,
                "temas_detectados": ", ".join(t.id_tema for t in detectados) or "(sin tema)",
                "bloques": ", ".join(sorted({t.bloque for t in detectados})) or "",
                "num_temas": len(detectados),
                "observaciones": "",
            }
        )
    hoja_frases = pd.DataFrame(filas)

    # --- Resumen por intencion ---
    temas_por_intencion: dict[str, Counter] = defaultdict(Counter)
    sin_tema: Counter = Counter()
    for texto, intencion in zip(datos.texto, datos.intencion):
        ids = detector.ids(str(texto))
        if ids:
            for id_tema in ids:
                temas_por_intencion[intencion][id_tema] += 1
        else:
            sin_tema[intencion] += 1

    resumen = []
    for intencion in sorted(datos.intencion.unique()):
        total = int((datos.intencion == intencion).sum())
        n_sin = sin_tema[intencion]
        n_con = total - n_sin
        conteo = temas_por_intencion[intencion]
        if n_con and intencion not in INTENCIONES_SIN_TEMA:
            tema_top, n_top = conteo.most_common(1)[0]
            concentracion = round(n_top / n_con, 3)
        else:
            tema_top, concentracion = "", ""
        resumen.append(
            {
                "intencion": intencion,
                "frases": total,
                "con_tema": n_con,
                "sin_tema": n_sin,
                "temas_distintos": len(conteo),
                "tema_mas_frecuente": tema_top,
                "concentracion": concentracion,
                "temas": ", ".join(f"{t}({n})" for t, n in conteo.most_common()),
            }
        )
    hoja_resumen = pd.DataFrame(resumen)

    hoja_instrucciones = pd.DataFrame(INSTRUCCIONES, columns=["indicacion", "comando"])

    with pd.ExcelWriter(RUTA_EXCEL, engine="openpyxl") as escritor:
        hoja_instrucciones.to_excel(escritor, sheet_name="instrucciones", index=False)
        hoja_frases.to_excel(escritor, sheet_name="frases", index=False)
        hoja_resumen.to_excel(escritor, sheet_name="por_intencion", index=False)

        anchos = {
            "instrucciones": {"A": 55, "B": 45},
            "frases": {"A": 10, "B": 60, "C": 17, "D": 30, "E": 22, "F": 10, "G": 40},
            "por_intencion": {"A": 17, "B": 8, "C": 10, "D": 10, "E": 16, "F": 24, "G": 14, "H": 70},
        }
        for nombre, columnas in anchos.items():
            hoja = escritor.sheets[nombre]
            for letra, ancho in columnas.items():
                hoja.column_dimensions[letra].width = ancho
            hoja.freeze_panes = "A2"

    print(f"Escrito: {RUTA_EXCEL}")
    print(f"  hoja 'frases':        {len(hoja_frases)} filas")
    print(f"  hoja 'por_intencion': {len(hoja_resumen)} intenciones")
    print("\nRecuerda: la fuente de verdad sigue siendo data/train.csv.")
    return 0


def escribir_csv(tabla: pd.DataFrame) -> None:
    """Escribe el CSV con comillas SOLO en la columna de texto.

    `to_csv` no permite entrecomillar una columna y no otra: QUOTE_MINIMAL
    quita las comillas de casi todas las frases y QUOTE_ALL se las pone
    tambien al encabezado y a las etiquetas. Las tres formas son CSV valido y
    pandas las lee igual, pero conservar el estilo del archivo escrito a mano
    evita que un viaje de ida y vuelta por Excel genere un diff de 400 lineas
    sin que haya cambiado ni una frase.
    """
    lineas = ["texto,intencion"]
    for texto, intencion in zip(tabla.texto, tabla.intencion):
        # En CSV, una comilla dentro de un campo entrecomillado se escapa
        # duplicandola.
        escapado = str(texto).replace('"', '""')
        lineas.append(f'"{escapado}",{intencion}')
    RUTA_TRAIN.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def importar() -> int:
    if not RUTA_EXCEL.exists():
        print(f"No existe {RUTA_EXCEL}. Corre el script sin --importar primero.")
        return 1

    hoja = pd.read_excel(RUTA_EXCEL, sheet_name="frases")

    faltan = {"texto", "intencion"} - set(hoja.columns)
    if faltan:
        print(f"La hoja 'frases' no tiene las columnas {faltan}")
        return 1

    nuevo = hoja[["texto", "intencion"]].copy()
    nuevo["texto"] = nuevo.texto.astype(str).str.strip()
    nuevo = nuevo[nuevo.texto.ne("") & nuevo.texto.ne("nan")]
    nuevo["intencion"] = nuevo.intencion.astype(str).str.strip()

    anterior = pd.read_csv(RUTA_TRAIN)
    escribir_csv(nuevo)

    print(f"Escrito: {RUTA_TRAIN}")
    print(f"  antes: {len(anterior)} frases")
    print(f"  ahora: {len(nuevo)} frases")
    print("\nAhora corre:")
    print("  python scripts/revisar_dataset.py")
    print("  pytest -q")
    return 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument(
        "--importar",
        action="store_true",
        help="Lee data/train.xlsx y sobrescribe data/train.csv con su contenido.",
    )
    argumentos = analizador.parse_args()
    return importar() if argumentos.importar else exportar()


if __name__ == "__main__":
    sys.exit(main())
