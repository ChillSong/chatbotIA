"""Genera `docs/conversaciones_ejemplo.md` ejecutando el bot real (Fase 8).

El archivo de conversaciones de ejemplo no se escribe a mano a proposito: si
se escribiera, nada garantizaria que el bot responda hoy lo que el documento
dice que responde. Este script conversa de verdad con `GestorDialogo`, copia
las respuestas tal como salieron y anota la regla que las produjo.

Cubre los seis escenarios minimos de la seccion 10 de la especificacion, y
verifica antes de empezar que ninguna frase del guion este en `data/train.csv`.

Uso:
    python scripts/generar_conversaciones.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import RUTA_TRAIN  # noqa: E402
from src.dialogo.estado import EstadoConversacion  # noqa: E402
from src.dialogo.gestor import GestorDialogo  # noqa: E402
from src.nlp.preprocesamiento import normalizar  # noqa: E402

SALIDA = Path(__file__).resolve().parent.parent / "docs" / "conversaciones_ejemplo.md"

# (titulo, que demuestra, turnos). Cada escenario arranca con estado limpio.
ESCENARIOS: list[tuple[str, str, list[str]]] = [
    (
        "1. Tres maneras distintas de pedir lo mismo",
        "La intencion se aprende, no se busca por palabras clave: tres frases "
        "sin vocabulario en comun piden la misma cosa y el clasificador las "
        "manda a `definicion`.",
        [
            "a ver, ¿qué viene siendo la memoria RAM?",
            "explicame el concepto de memoria RAM",
            "dime de que se trata la RAM",
        ],
    ),
    (
        "2. Cadena de tres turnos: el tema se arrastra solo",
        "El usuario nombra el tema una sola vez. Los turnos siguientes no lo "
        "repiten y el gestor lo toma del estado de la conversacion.",
        [
            "me explicas qué es el hardware",
            "¿y cómo funciona?",
            "¿en qué se diferencia del software?",
        ],
    ),
    (
        "3. Elipsis: el usuario solo dice el tema nuevo",
        "\"¿y la RAM?\" no es una pregunta completa: no dice que se quiere "
        "saber. La regla R3 hereda la intencion del turno anterior.",
        [
            "oye, ¿qué es la CPU?",
            "¿y la RAM?",
        ],
    ),
    (
        "4. Ambiguedad: el bot pregunta en vez de adivinar",
        "Cuando dos intenciones quedan a menos de 0.15 de probabilidad, o "
        "cuando falta el tema, el bot pide la aclaracion y la resuelve en el "
        "turno siguiente con la regla R2.",
        [
            "¿y para qué sirve?",
            "del almacenamiento",
        ],
    ),
    (
        "5. Fuera del dominio",
        "El bot tiene una frontera y la reconoce: precios, soporte tecnico y "
        "cualquier cosa ajena a la computacion se responden diciendo que no "
        "es su tema, sin inventar.",
        [
            "¿me recomiendas una laptop para edición de video?",
            "¿quién ganó el partido de ayer?",
        ],
    ),
    (
        "6. Reinicio: despues de borrar el contexto hace falta el tema",
        "Tras `reiniciar`, la misma pregunta de seguimiento que antes "
        "funcionaba ya no tiene de donde sacar el tema, y el bot lo pide.",
        [
            "¿qué es el disco duro?",
            "olvida todo y empecemos otra vez",
            "¿y cómo funciona?",
        ],
    ),
]


def frases_del_guion() -> list[str]:
    return [frase for _, _, turnos in ESCENARIOS for frase in turnos]


def verificar_fuera_de_train() -> None:
    """Aborta si alguna frase del guion aparece en train.csv.

    Una conversacion de ejemplo escrita con frases de entrenamiento no
    demuestra nada: el modelo ya las vio.
    """
    entrenamiento = {
        normalizar(t) for t in pd.read_csv(RUTA_TRAIN)["texto"].astype(str)
    }
    repetidas = [f for f in frases_del_guion() if normalizar(f) in entrenamiento]
    if repetidas:
        raise SystemExit(
            "Estas frases del guion SI estan en train.csv; cambialas:\n  - "
            + "\n  - ".join(repetidas)
        )


def bloque_de_escenario(
    gestor: GestorDialogo, titulo: str, nota: str, turnos: list[str]
) -> list[str]:
    estado = EstadoConversacion()
    lineas = [f"## {titulo}", "", nota, "", "| Turno | Usuario | Bot | Regla |", "|---|---|---|---|"]
    for numero, mensaje in enumerate(turnos, start=1):
        respuesta = gestor.responder(mensaje, estado)
        regla = respuesta.debug["regla"].split(" ")[0]
        intencion = respuesta.debug["intencion"]
        probabilidad = respuesta.debug["probabilidad"]
        texto = respuesta.texto.replace("|", "/").replace("\n", " ")
        lineas.append(
            f"| {numero} | {mensaje} | {texto} | `{regla}` "
            f"({intencion}, p={probabilidad:.2f}) |"
        )
    lineas.append("")
    return lineas


def generar() -> str:
    gestor = GestorDialogo()
    lineas = [
        "# Conversaciones de ejemplo",
        "",
        "Las seis conversaciones de la seccion 10 de la especificacion, "
        "ejecutadas contra el bot real. **Este archivo lo genera un programa**",
        "(`python scripts/generar_conversaciones.py`): las respuestas son las "
        "que el bot dio, no las que nos gustaria que diera.",
        "",
        f"Modelo: `{gestor.clasificador.nombre_modelo}`, "
        f"umbral tau = {gestor.clasificador.umbral:.2f}, "
        f"margen = {gestor.clasificador.margen_ambiguedad:.2f}.",
        "",
        "La columna *Regla* dice cual de las nueve reglas de contexto produjo "
        "la respuesta, con la intencion que predijo el clasificador y su "
        "probabilidad. Que esa informacion exista para cada turno es lo que "
        "permite explicar cualquier contestacion del bot.",
        "",
        "Ninguna frase del guion aparece en `data/train.csv`; el script lo "
        "verifica antes de empezar.",
        "",
    ]
    for titulo, nota, turnos in ESCENARIOS:
        lineas += bloque_de_escenario(gestor, titulo, nota, turnos)
    return "\n".join(lineas)


if __name__ == "__main__":
    verificar_fuera_de_train()
    texto = generar()
    SALIDA.write_text(texto, encoding="utf-8")
    print(f"Escrito: {SALIDA}")
