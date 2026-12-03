"""Cliente de consola de CompuGuia.

Habla con el nucleo directamente, sin pasar por la API: es la forma mas corta
de probar el chatbot y la que se usa para depurar. Si la consola funciona y el
navegador no, el problema esta en la API o en el frontend, no en el bot.

Uso:
    python cli.py             # conversacion normal
    python cli.py --debug     # muestra la intencion, las probabilidades y la regla

Comandos dentro de la conversacion:
    /reiniciar   borra el contexto
    /debug       enciende o apaga la informacion de depuracion
    /ayuda       recuerda los comandos
    /salir       termina
"""

from __future__ import annotations

import argparse
import sys
import textwrap

from src.dialogo.estado import EstadoConversacion
from src.dialogo.gestor import GestorDialogo

ANCHO = 76

AYUDA = """Comandos: /reiniciar  /debug  /ayuda  /salir
Escribe lo que quieras preguntar sobre computacion y pulsa Enter."""


def imprimir_bot(texto: str) -> None:
    """Escribe la respuesta con sangria, para distinguirla de lo que escribe el usuario."""
    lineas = textwrap.wrap(texto, width=ANCHO)
    for numero, linea in enumerate(lineas):
        etiqueta = "CompuGuia:" if numero == 0 else " " * 10
        print(f"{etiqueta} {linea}")


def imprimir_depuracion(depuracion: dict) -> None:
    """Muestra como se llego a la respuesta: la parte interesante para la clase."""
    print(
        f"           [regla {depuracion['regla']} | "
        f"intencion {depuracion['intencion']} p={depuracion['probabilidad']:.2f} "
        f"(2a: {depuracion['segunda_intencion']} {depuracion['probabilidad_segunda']:.2f}, "
        f"margen {depuracion['margen']:.2f}, umbral {depuracion['umbral']:.2f})]"
    )
    print(
        f"           [temas {depuracion['temas_detectados'] or '-'} | "
        f"aplicado {depuracion['intencion_aplicada']} sobre "
        f"{depuracion['tema_aplicado'] or '-'} | estado {depuracion['estado']}]"
    )


def main() -> int:
    analizador = argparse.ArgumentParser(description="Chatbot CompuGuia en consola.")
    analizador.add_argument(
        "--debug",
        action="store_true",
        help="muestra la intencion, las probabilidades y la regla de cada respuesta",
    )
    argumentos = analizador.parse_args()
    depurar = argumentos.debug

    print("Cargando el modelo...")
    try:
        gestor = GestorDialogo()
    except FileNotFoundError as error:
        print(f"\nNo se pudo cargar el modelo: {error}")
        return 1

    estado = EstadoConversacion()
    print()
    print("=" * ANCHO)
    print("CompuGuia - tutor de introduccion a la computacion")
    print(
        f"Modelo: {gestor.clasificador.nombre_modelo} | "
        f"umbral {gestor.clasificador.umbral:.2f} | "
        f"depuracion {'encendida' if depurar else 'apagada'}"
    )
    print("=" * ANCHO)
    print(AYUDA)
    print()

    while True:
        try:
            mensaje = input("Tu: ").strip()
        except (EOFError, KeyboardInterrupt):
            # Ctrl-C o Ctrl-D: se sale sin traza de error.
            print("\nHasta luego.")
            return 0

        if not mensaje:
            continue

        if mensaje.startswith("/"):
            comando = mensaje.lower()
            if comando in ("/salir", "/exit", "/quit"):
                print("Hasta luego.")
                return 0
            if comando == "/reiniciar":
                estado.reiniciar()
                print("(contexto borrado)")
                print()
                continue
            if comando == "/debug":
                depurar = not depurar
                print(f"(depuracion {'encendida' if depurar else 'apagada'})")
                print()
                continue
            if comando == "/ayuda":
                print(AYUDA)
                print()
                continue
            print(f"(comando desconocido: {mensaje})")
            print()
            continue

        respuesta = gestor.responder(mensaje, estado)
        imprimir_bot(respuesta.texto)
        if depurar:
            imprimir_depuracion(respuesta.debug)
        print()


if __name__ == "__main__":
    sys.exit(main())
