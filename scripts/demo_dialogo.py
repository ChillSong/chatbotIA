"""Conversaciones de demostracion del gestor de dialogo (Fase 5).

Ejecuta cuatro conversaciones completas contra el bot real y muestra, debajo
de cada respuesta, la regla que se aplico y por que. Sirve como evidencia de
que el contexto funciona y como guion para la presentacion.

Ninguna frase esta en train.csv: el script lo verifica antes de empezar.

Uso:
    python scripts/demo_dialogo.py
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import RUTA_TRAIN  # noqa: E402
from src.dialogo.estado import EstadoConversacion  # noqa: E402
from src.dialogo.gestor import GestorDialogo  # noqa: E402
from src.nlp.preprocesamiento import normalizar  # noqa: E402

CONVERSACIONES: list[tuple[str, list[str]]] = [
    (
        "Cadena de contexto: el tema se arrastra solo",
        [
            "hola, buenas",
            "¿qué es el procesador?",
            "¿y cómo trabaja por dentro?",
            "¿en qué se distingue de la memoria RAM?",
            "gracias, quedo clarisimo",
        ],
    ),
    (
        "Elipsis: el usuario solo dice el tema nuevo",
        [
            "¿cómo trabaja por dentro el procesador?",
            "¿y la RAM?",
            "¿y la tarjeta grafica?",
        ],
    ),
    (
        "Aclaraciones: el bot pregunta en vez de adivinar",
        [
            "¿y cómo trabaja por dentro?",
            "del almacenamiento",
            "¿qué hay de la nube?",
            "la definición",
        ],
    ),
    (
        "Limites: reinicio, fuera de dominio y falta de contenido",
        [
            "¿qué es el procesador?",
            "olvida todo y empecemos otra vez",
            "¿y cómo trabaja por dentro?",
            "¿cuánto cuesta un procesador bueno?",
            "mmm pffs nrtk",
            "cuéntame la historia de la tarjeta grafica",
        ],
    ),
]

EXPLICACION = {
    "R1": "reinicio: se borro todo el contexto",
    "R2": "completa una aclaracion que el bot habia dejado pendiente",
    "R3": "elipsis: hereda la intencion del turno anterior",
    "R4": "poca confianza: no adivina",
    "R5": "dos intenciones empatadas: pregunta cual",
    "R6": "intencion de contenido; el tema sale del mensaje o del contexto",
    "R7": "comparacion entre dos temas",
    "R7/R8": "comparacion que no esta en la base: lo dice y sugiere",
    "R2/R8": "la combinacion tema+intencion no existe en la base",
    "R8": "la combinacion tema+intencion no existe en la base",
    "R9": "intencion social o fuera de dominio: no toca el tema actual",
}


def main() -> None:
    gestor = GestorDialogo()
    entrenamiento = {
        normalizar(t) for t in pd.read_csv(RUTA_TRAIN)["texto"].astype(str)
    }

    print(f"Modelo: {gestor.clasificador.nombre_modelo}   "
          f"tau = {gestor.clasificador.umbral:.2f}   "
          f"margen = {gestor.clasificador.margen_ambiguedad:.2f}")

    for titulo, mensajes in CONVERSACIONES:
        print()
        print("=" * 78)
        print(titulo)
        print("=" * 78)
        estado = EstadoConversacion()
        for mensaje in mensajes:
            if normalizar(mensaje) in entrenamiento:
                raise SystemExit(f"La frase {mensaje!r} esta en train.csv; cambiala.")
            respuesta = gestor.responder(mensaje, estado)
            depuracion = respuesta.debug

            print()
            print(f"Usuario: {mensaje}")
            for linea in textwrap.wrap(respuesta.texto, width=74):
                print(f"Bot:     {linea}")
            regla = depuracion["regla"]
            print(
                f"         [{regla} - {EXPLICACION.get(regla, '')}]"
            )
            print(
                f"         intencion={depuracion['intencion']} "
                f"p={depuracion['probabilidad']:.2f} "
                f"temas={depuracion['temas_detectados'] or '-'} "
                f"tema_actual={estado.tema_actual}"
            )

    print()
    print("Ninguna frase de esta demostracion aparece en train.csv.")


if __name__ == "__main__":
    main()
