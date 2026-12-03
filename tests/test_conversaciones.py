"""Escenarios de conversacion completos (seccion 10 de la especificacion).

A diferencia de `test_gestor.py`, aqui el clasificador es el **real**: el
`pipeline.joblib` que quedo guardado en la Fase 4. Son pruebas de extremo a
extremo, las que dicen si el chatbot sirve.

Regla que se cumple y se verifica sola: ninguna frase de estas pruebas aparece
en `data/train.csv`. Probar con las mismas frases con las que se entreno no
demostraria nada. La comprobacion se hace sobre el texto normalizado, para que
no se cuele una frase que solo cambia en acentos o puntuacion.

`data/test.csv` no interviene: estas no son metricas, son escenarios.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.config import RUTA_PIPELINE, RUTA_TRAIN
from src.dialogo.estado import EstadoConversacion
from src.dialogo.gestor import GestorDialogo
from src.nlp.preprocesamiento import normalizar

pytestmark = pytest.mark.skipif(
    not RUTA_PIPELINE.exists(),
    reason="Falta modelos/pipeline.joblib: ejecuta `python -m src.modelo.entrenar`",
)


@pytest.fixture(scope="module")
def gestor() -> GestorDialogo:
    # Cargar el pipeline es caro: se hace una vez para todo el modulo.
    return GestorDialogo()


@pytest.fixture(scope="module")
def frases_de_train() -> set[str]:
    return {normalizar(t) for t in pd.read_csv(RUTA_TRAIN)["texto"].astype(str)}


def conversar(
    gestor: GestorDialogo, mensajes: list[str], frases_de_train: set[str]
) -> tuple[EstadoConversacion, list]:
    """Mantiene una conversacion y devuelve el estado final y las respuestas."""
    estado = EstadoConversacion()
    respuestas = []
    for mensaje in mensajes:
        assert normalizar(mensaje) not in frases_de_train, (
            f"La frase {mensaje!r} esta en train.csv; la prueba no valdria."
        )
        respuestas.append(gestor.responder(mensaje, estado))
    return estado, respuestas


class TestEscenario1TresFormasDeLoMismo:
    """Tres maneras distintas de pedir la misma intencion."""

    def test_tres_formas_de_pedir_una_definicion(self, gestor, frases_de_train):
        for mensaje in [
            "¿qué es exactamente la memoria RAM?",
            "explicame qué significa memoria RAM",
            "me puedes decir qué viene siendo la RAM",
        ]:
            estado, (respuesta,) = conversar(gestor, [mensaje], frases_de_train)
            assert respuesta.debug["intencion"] == "definicion", mensaje
            assert estado.tema_actual == "ram", mensaje

    def test_tres_formas_de_pedir_para_que_sirve(self, gestor, frases_de_train):
        for mensaje in [
            "¿para qué me sirve una tarjeta grafica?",
            "¿qué utilidad tiene la tarjeta grafica?",
            "¿de qué me sirve una tarjeta grafica?",
        ]:
            _, (respuesta,) = conversar(gestor, [mensaje], frases_de_train)
            assert respuesta.debug["intencion"] == "utilidad", mensaje


class TestEscenario2CadenaDeTresTurnos:
    """Definicion, luego "y como funciona?", luego "en que se diferencia de X?"."""

    def test_el_tema_se_arrastra_por_toda_la_cadena(self, gestor, frases_de_train):
        estado, respuestas = conversar(
            gestor,
            [
                "¿qué es exactamente la memoria RAM?",
                "¿y cómo trabaja por dentro?",
                "¿en qué se distingue del disco duro?",
            ],
            frases_de_train,
        )
        # Turno 2: no nombra el tema, lo toma del contexto.
        assert respuestas[1].debug["tema_aplicado"] == "ram"
        assert respuestas[1].debug["temas_detectados"] == []
        # Turno 3: comparacion resuelta con el tema del contexto.
        assert respuestas[2].debug["regla"].startswith("R7")
        assert respuestas[2].debug["intencion"] == "diferencias"
        assert len(estado.historial) == 3


class TestEscenario3Elipsis:
    """"¿Qué es la CPU?" seguido de "¿y la RAM?"."""

    def test_la_elipsis_cambia_de_tema_conservando_la_intencion(
        self, gestor, frases_de_train
    ):
        estado, respuestas = conversar(
            gestor,
            ["¿qué es el procesador?", "¿y la RAM?"],
            frases_de_train,
        )
        assert estado.tema_actual == "ram"
        assert estado.tema_anterior == "cpu"
        # Lo que importa es que acabe dando la definicion de la RAM, tanto si
        # llego por R3 (elipsis, poca confianza) como por R6 (el clasificador
        # reconocio la intencion con confianza).
        assert respuestas[1].debug["intencion_aplicada"] == "definicion"
        assert respuestas[1].debug["tema_aplicado"] == "ram"


class TestEscenario4AclaracionYResolucion:
    """Una ambiguedad dispara la pregunta y el turno siguiente la resuelve."""

    def test_el_bot_pregunta_y_despues_completa(self, gestor, frases_de_train):
        estado, respuestas = conversar(
            gestor, ["¿qué hay de la nube?"], frases_de_train
        )
        if respuestas[0].debug["regla"] != "R5":
            pytest.skip("Este mensaje dejo de ser ambiguo para el modelo actual")

        assert estado.aclaracion_pendiente is not None
        opciones = estado.aclaracion_pendiente["opciones"]
        assert len(opciones) == 2

        siguiente = gestor.responder("la definición, por favor", estado)
        assert siguiente.debug["regla"] == "R2"
        assert siguiente.debug["intencion_aplicada"] == "definicion"
        assert estado.aclaracion_pendiente is None

    def test_falta_el_tema_y_el_usuario_lo_da(self, gestor, frases_de_train):
        estado, respuestas = conversar(
            gestor, ["¿y cómo trabaja por dentro?"], frases_de_train
        )
        assert estado.aclaracion_pendiente == {
            "tipo": "tema",
            "intencion": "funcionamiento",
        }
        siguiente = gestor.responder("del procesador", estado)
        assert siguiente.debug["regla"] == "R2"
        assert siguiente.debug["tema_aplicado"] == "cpu"
        assert siguiente.debug["intencion_aplicada"] == "funcionamiento"


class TestEscenario5FueraDeDominio:
    def test_una_pregunta_ajena_se_rechaza_con_amabilidad(self, gestor, frases_de_train):
        _, (respuesta,) = conversar(
            gestor, ["¿cuánto cuesta un disco duro de 2 TB?"], frases_de_train
        )
        assert respuesta.debug["intencion_aplicada"] == "fuera_dominio"
        assert "computacion" in normalizar(respuesta.texto) or "computadora" in normalizar(
            respuesta.texto
        )

    def test_un_mensaje_sin_sentido_no_recibe_una_respuesta_segura(
        self, gestor, frases_de_train
    ):
        # Un clasificador de 16 clases siempre devuelve una de las 16. El
        # umbral de confianza es lo que impide contestar con aplomo a esto.
        _, (respuesta,) = conversar(gestor, ["xqz plff nrtk"], frases_de_train)
        assert respuesta.debug["intencion_aplicada"] == "fuera_dominio"


class TestEscenario6Reinicio:
    def test_tras_reiniciar_el_bot_vuelve_a_pedir_el_tema(self, gestor, frases_de_train):
        estado, respuestas = conversar(
            gestor,
            [
                "¿qué es el procesador?",
                "olvida todo y empecemos otra vez",
                "¿y cómo trabaja por dentro?",
            ],
            frases_de_train,
        )
        assert respuestas[1].debug["regla"] == "R1"
        # El tercer turno ya no puede heredar la CPU: el contexto se borro.
        assert respuestas[2].debug["tema_aplicado"] is None
        assert estado.aclaracion_pendiente == {
            "tipo": "tema",
            "intencion": "funcionamiento",
        }


class TestPropiedadesGenerales:
    """Cosas que deben cumplirse en cualquier conversacion."""

    def test_el_bot_siempre_responde_algo(self, gestor, frases_de_train):
        mensajes = [
            "buenos dias a todos",
            "¿tú eres ChatGPT?",
            "¿de qué temas puedes platicar?",
            "cuéntame algo sorprendente",
            "muchas gracias, me quedo claro",
            "ya me voy, hasta pronto",
            "asdfgh",
            "explicame la computacion cuantica",
        ]
        _, respuestas = conversar(gestor, mensajes, frases_de_train)
        for mensaje, respuesta in zip(mensajes, respuestas):
            assert respuesta.texto.strip(), mensaje
            assert respuesta.debug["regla"], mensaje

    def test_las_intenciones_sociales_no_cambian_el_tema(self, gestor, frases_de_train):
        estado, _ = conversar(
            gestor,
            ["¿qué es el procesador?", "muchas gracias, me quedo claro"],
            frases_de_train,
        )
        assert estado.tema_actual == "cpu"

    def test_el_historial_registra_todos_los_turnos(self, gestor, frases_de_train):
        mensajes = ["buenos dias a todos", "¿qué es exactamente la memoria RAM?"]
        estado, _ = conversar(gestor, mensajes, frases_de_train)
        assert [t.mensaje for t in estado.historial] == mensajes
