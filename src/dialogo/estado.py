"""Estado de una conversacion con CompuGuia.

El clasificador no tiene memoria: cada mensaje lo clasifica solo. Toda la
continuidad de la conversacion ("y la RAM?", "en que se diferencia?") vive
aqui. Es un objeto por sesion, que la API guarda en un diccionario y la
consola mantiene en una variable.

Lo que se guarda y por que:

- `tema_actual`      de que se esta hablando ahora; lo usan R6 y R7
- `tema_anterior`    el tema previo; lo usa R7 cuando no se nombra ninguno
- `ultima_intencion` que se pregunto la ultima vez; la hereda la elipsis (R3)
- `aclaracion_pendiente`  que pregunta dejo el bot sin contestar (R2)
- `historial`        los turnos, para depuracion y para el reporte
- `respuestas_usadas`  que variantes ya se dijeron, para no repetirlas
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.conocimiento.base import RegistroDeUso

# Intenciones sociales: no hablan de ningun tema, asi que no deben tocar
# `tema_actual` (regla R9). Si el usuario dice "gracias" en mitad de una
# conversacion sobre la CPU, el siguiente "y como funciona?" sigue siendo
# sobre la CPU.
INTENCIONES_SOCIALES = (
    "saludo",
    "despedida",
    "agradecimiento",
    "capacidades",
    "sobre_el_bot",
)


@dataclass
class Turno:
    """Un intercambio: lo que escribio el usuario y lo que contesto el bot."""

    mensaje: str
    respuesta: str
    intencion: str
    tema: str | None
    regla: str


@dataclass
class EstadoConversacion:
    """Memoria de una sesion.

    Se crea vacia y se va llenando. `reiniciar()` la devuelve al punto de
    partida sin tener que construir otro objeto, para que la API no tenga que
    cambiar la referencia que guarda en su diccionario de sesiones.
    """

    tema_actual: str | None = None
    tema_anterior: str | None = None
    ultima_intencion: str | None = None
    aclaracion_pendiente: dict[str, Any] | None = None
    historial: list[Turno] = field(default_factory=list)
    respuestas_usadas: RegistroDeUso = field(default_factory=RegistroDeUso)

    # ------------------------------------------------------------------
    # Tema
    # ------------------------------------------------------------------

    def fijar_tema(self, id_tema: str) -> None:
        """Pasa a hablar de otro tema, recordando cual era el anterior.

        Si el usuario repite el mismo tema no se pisa `tema_anterior`: de lo
        contrario dos preguntas seguidas sobre la RAM dejarian
        `tema_anterior = "ram"` y la regla R7 ("en que se diferencian?") se
        quedaria comparando la RAM consigo misma.
        """
        if id_tema != self.tema_actual:
            self.tema_anterior = self.tema_actual
            self.tema_actual = id_tema

    # ------------------------------------------------------------------
    # Aclaraciones
    # ------------------------------------------------------------------

    def dejar_pendiente(self, tipo: str, **datos: Any) -> None:
        """Anota que el bot hizo una pregunta y espera respuesta.

        `tipo` dice que le falta al bot:

        - "tema"        sabe que quiere el usuario, no de que
        - "intencion"   sabe el tema, no que quiere saber de el
        - "opciones"    dos intenciones empatadas, ofrecio elegir (R5)
        - "comparacion" quiere comparar y le falta el segundo tema
        """
        self.aclaracion_pendiente = {"tipo": tipo, **datos}

    def resolver_pendiente(self) -> dict[str, Any] | None:
        """Devuelve la aclaracion pendiente y la da por atendida."""
        pendiente = self.aclaracion_pendiente
        self.aclaracion_pendiente = None
        return pendiente

    # ------------------------------------------------------------------
    # Historial y reinicio
    # ------------------------------------------------------------------

    def registrar(
        self, mensaje: str, respuesta: str, intencion: str, tema: str | None, regla: str
    ) -> None:
        self.historial.append(Turno(mensaje, respuesta, intencion, tema, regla))

    def reiniciar(self) -> None:
        """Borra el contexto por completo (regla R1).

        Tambien borra `respuestas_usadas`: tras un reinicio la conversacion
        empieza de cero, asi que volver a oir la primera variante de una
        respuesta no es una repeticion molesta.
        """
        self.tema_actual = None
        self.tema_anterior = None
        self.ultima_intencion = None
        self.aclaracion_pendiente = None
        self.historial.clear()
        self.respuestas_usadas.limpiar()

    # ------------------------------------------------------------------
    # Depuracion
    # ------------------------------------------------------------------

    def resumen(self) -> dict[str, Any]:
        """Foto del estado para el modo depuracion de la consola y la API."""
        return {
            "tema_actual": self.tema_actual,
            "tema_anterior": self.tema_anterior,
            "ultima_intencion": self.ultima_intencion,
            "aclaracion_pendiente": self.aclaracion_pendiente,
            "turnos": len(self.historial),
        }
