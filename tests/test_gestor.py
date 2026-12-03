"""Pruebas de las nueve reglas del gestor de dialogo (Fase 5).

Casi todas usan un clasificador **falso**, que devuelve la intencion y las
probabilidades que la prueba decida. No es una trampa: aqui se prueban las
reglas, no el modelo. Si estas pruebas usaran el clasificador real, una mejora
del modelo podria romperlas sin que ninguna regla hubiera cambiado, y una regla
rota podria pasar inadvertida porque el modelo acerto por otro camino.

El modelo real se prueba en `tests/test_modelo.py`; las dos piezas juntas, en
`tests/test_conversaciones.py`.
"""

from __future__ import annotations

import pytest

from src.conocimiento.base import BaseConocimiento
from src.conocimiento.detector_temas import DetectorTemas
from src.dialogo.estado import EstadoConversacion
from src.dialogo.gestor import GestorDialogo
from src.modelo.clasificador import Prediccion

UMBRAL = 0.30
MARGEN = 0.15


class ClasificadorFalso:
    """Clasificador de mentira: devuelve lo que la prueba le diga.

    `respuestas` asocia un mensaje exacto con (intencion, p1, segunda, p2).
    Cualquier mensaje no listado sale como `fuera_dominio` con poca confianza.
    """

    def __init__(self, respuestas: dict[str, tuple[str, float, str, float]]):
        self.respuestas = respuestas
        self.umbral = UMBRAL
        self.margen_ambiguedad = MARGEN
        self.clases: list[str] = []

    def clasificar(self, mensaje: str) -> Prediccion:
        intencion, p1, segunda, p2 = self.respuestas.get(
            mensaje, ("fuera_dominio", 0.18, "despedida", 0.10)
        )
        return Prediccion(
            intencion=intencion,
            probabilidad=p1,
            segunda=segunda,
            probabilidad_segunda=p2,
            baja_confianza=p1 < UMBRAL,
            ambigua=(p1 - p2) < MARGEN,
            probabilidades={intencion: p1, segunda: p2},
        )


def gestor_con(respuestas: dict[str, tuple[str, float, str, float]]) -> GestorDialogo:
    return GestorDialogo(
        clasificador=ClasificadorFalso(respuestas),
        detector=DetectorTemas(),
        base=BaseConocimiento(),
    )


# Atajo para los casos seguros y sin ambiguedad.
def seguro(intencion: str) -> tuple[str, float, str, float]:
    return (intencion, 0.90, "fuera_dominio", 0.02)


class TestR1Reiniciar:
    def test_borra_todo_el_contexto(self):
        gestor = gestor_con({"reinicia": seguro("reiniciar")})
        estado = EstadoConversacion(
            tema_actual="ram", tema_anterior="cpu", ultima_intencion="definicion"
        )
        estado.dejar_pendiente("tema", intencion="historia")
        respuesta = gestor.responder("reinicia", estado)

        assert respuesta.debug["regla"] == "R1"
        assert estado.tema_actual is None
        assert estado.tema_anterior is None
        assert estado.ultima_intencion is None
        assert estado.aclaracion_pendiente is None

    def test_gana_incluso_con_una_aclaracion_pendiente(self):
        # R1 es la de mayor prioridad: el usuario puede abandonar una
        # aclaracion a medias reiniciando.
        gestor = gestor_con({"reinicia": seguro("reiniciar")})
        estado = EstadoConversacion()
        estado.dejar_pendiente("tema", intencion="definicion")
        assert gestor.responder("reinicia", estado).debug["regla"] == "R1"


class TestR2Pendiente:
    def test_el_usuario_da_el_tema_que_faltaba(self):
        gestor = gestor_con(
            {"como funciona": seguro("funcionamiento"), "la ram": seguro("definicion")}
        )
        estado = EstadoConversacion()
        gestor.responder("como funciona", estado)  # R6: pide el tema
        assert estado.aclaracion_pendiente["tipo"] == "tema"

        respuesta = gestor.responder("la ram", estado)
        assert respuesta.debug["regla"] == "R2"
        # Se ejecuta la intencion que quedo pendiente, no la del mensaje nuevo.
        assert respuesta.debug["intencion_aplicada"] == "funcionamiento"
        assert estado.tema_actual == "ram"
        assert estado.aclaracion_pendiente is None

    def test_el_usuario_elige_una_de_las_dos_opciones_por_su_nombre(self):
        gestor = gestor_con({"mejor la definicion": seguro("definicion")})
        estado = EstadoConversacion(tema_actual="cpu")
        estado.dejar_pendiente("opciones", tema="cpu", opciones=["definicion", "ejemplos"])

        respuesta = gestor.responder("mejor la definicion", estado)
        assert respuesta.debug["regla"] == "R2"
        assert respuesta.debug["intencion_aplicada"] == "definicion"

    def test_una_pendiente_que_no_se_resuelve_se_descarta(self):
        # Sin descartarla, el bot repetiria la misma pregunta para siempre.
        gestor = gestor_con({"hola": seguro("saludo")})
        estado = EstadoConversacion()
        estado.dejar_pendiente("tema", intencion="historia")

        respuesta = gestor.responder("hola", estado)
        assert respuesta.debug["regla"] == "R9"
        assert estado.aclaracion_pendiente is None


class TestR3Elipsis:
    def test_hereda_la_intencion_anterior_sobre_el_tema_nuevo(self):
        # "y la RAM?": poca confianza, pero el tema es explicito.
        gestor = gestor_con({"y la ram": ("definicion", 0.22, "utilidad", 0.15)})
        estado = EstadoConversacion(tema_actual="cpu", ultima_intencion="funcionamiento")

        respuesta = gestor.responder("y la ram", estado)
        assert respuesta.debug["regla"] == "R3"
        assert respuesta.debug["intencion_aplicada"] == "funcionamiento"
        assert estado.tema_actual == "ram"
        assert estado.tema_anterior == "cpu"

    def test_se_puede_encadenar(self):
        gestor = gestor_con(
            {
                "y la ram": ("definicion", 0.22, "utilidad", 0.15),
                "y la gpu": ("definicion", 0.21, "utilidad", 0.14),
            }
        )
        estado = EstadoConversacion(tema_actual="cpu", ultima_intencion="funcionamiento")
        gestor.responder("y la ram", estado)
        respuesta = gestor.responder("y la gpu", estado)
        assert respuesta.debug["regla"] == "R3"
        assert respuesta.debug["intencion_aplicada"] == "funcionamiento"
        assert estado.tema_actual == "gpu"

    def test_sin_intencion_previa_no_hay_nada_que_heredar(self):
        gestor = gestor_con({"y la ram": ("definicion", 0.22, "utilidad", 0.15)})
        estado = EstadoConversacion()
        assert gestor.responder("y la ram", estado).debug["regla"] == "R4"


class TestR4BajaConfianza:
    def test_sin_tema_es_fuera_de_dominio(self):
        gestor = gestor_con({"blabla": ("definicion", 0.12, "utilidad", 0.10)})
        estado = EstadoConversacion()
        respuesta = gestor.responder("blabla", estado)
        assert respuesta.debug["regla"] == "R4"
        assert respuesta.debug["intencion_aplicada"] == "fuera_dominio"

    def test_con_tema_pide_aclarar_la_intencion(self):
        gestor = gestor_con({"la ram pues": ("definicion", 0.15, "utilidad", 0.12)})
        estado = EstadoConversacion()
        respuesta = gestor.responder("la ram pues", estado)
        assert respuesta.debug["regla"] == "R4"
        assert estado.aclaracion_pendiente == {"tipo": "intencion", "tema": "ram"}
        assert "memoria RAM" in respuesta.texto


class TestR5Ambiguedad:
    def test_pregunta_cual_de_las_dos_y_guarda_la_pendiente(self):
        gestor = gestor_con({"que hay de la nube": ("definicion", 0.40, "actualidad", 0.27)})
        estado = EstadoConversacion()
        respuesta = gestor.responder("que hay de la nube", estado)

        assert respuesta.debug["regla"] == "R5"
        assert estado.aclaracion_pendiente["opciones"] == ["definicion", "actualidad"]
        assert "su definición" in respuesta.texto

    def test_no_se_aplica_si_una_de_las_dos_no_es_de_contenido(self):
        # Empate entre saludo y definicion: preguntar "quieres un saludo o una
        # definicion?" no tiene sentido. Se responde lo mas probable.
        gestor = gestor_con({"que onda con la gpu": ("saludo", 0.42, "definicion", 0.35)})
        estado = EstadoConversacion()
        assert gestor.responder("que onda con la gpu", estado).debug["regla"] == "R9"

    def test_la_resolucion_usa_el_tema_que_se_guardo(self):
        gestor = gestor_con(
            {
                "que hay de la nube": ("definicion", 0.40, "actualidad", 0.27),
                "la definicion": seguro("definicion"),
            }
        )
        estado = EstadoConversacion()
        gestor.responder("que hay de la nube", estado)
        respuesta = gestor.responder("la definicion", estado)
        assert respuesta.debug["regla"] == "R2"
        assert respuesta.debug["tema_aplicado"] == "nube"


class TestR6TemaPorContexto:
    def test_usa_el_tema_actual_cuando_el_mensaje_no_lo_nombra(self):
        gestor = gestor_con({"como funciona": seguro("funcionamiento")})
        estado = EstadoConversacion(tema_actual="cpu")
        respuesta = gestor.responder("como funciona", estado)
        assert respuesta.debug["regla"] == "R6"
        assert respuesta.debug["tema_aplicado"] == "cpu"

    def test_sin_tema_actual_pide_el_tema(self):
        gestor = gestor_con({"como funciona": seguro("funcionamiento")})
        estado = EstadoConversacion()
        respuesta = gestor.responder("como funciona", estado)
        assert respuesta.debug["regla"] == "R6"
        assert estado.aclaracion_pendiente == {"tipo": "tema", "intencion": "funcionamiento"}

    def test_un_dato_curioso_no_necesita_tema(self):
        gestor = gestor_con({"dime algo curioso": seguro("dato_curioso")})
        estado = EstadoConversacion()
        respuesta = gestor.responder("dime algo curioso", estado)
        assert respuesta.debug["regla"] == "R6"
        assert estado.aclaracion_pendiente is None


class TestR7Diferencias:
    def test_dos_temas_en_el_mensaje(self):
        gestor = gestor_con({"diferencia entre ram y disco duro": seguro("diferencias")})
        estado = EstadoConversacion()
        respuesta = gestor.responder("diferencia entre ram y disco duro", estado)
        assert respuesta.debug["regla"] == "R7"
        assert len(respuesta.texto) > 50

    def test_un_tema_se_compara_contra_el_actual(self):
        gestor = gestor_con({"y contra el disco duro": seguro("diferencias")})
        estado = EstadoConversacion(tema_actual="ram")
        assert gestor.responder("y contra el disco duro", estado).debug["regla"] == "R7"

    def test_sin_temas_usa_el_anterior_contra_el_actual(self):
        gestor = gestor_con({"en que se diferencian": seguro("diferencias")})
        estado = EstadoConversacion(tema_actual="ram", tema_anterior="almacenamiento")
        respuesta = gestor.responder("en que se diferencian", estado)
        assert respuesta.debug["regla"] == "R7"
        assert estado.aclaracion_pendiente is None

    def test_con_un_solo_tema_disponible_pide_el_segundo(self):
        gestor = gestor_con({"en que se diferencian": seguro("diferencias")})
        estado = EstadoConversacion(tema_actual="ram")
        respuesta = gestor.responder("en que se diferencian", estado)
        assert respuesta.debug["regla"] == "R7"
        assert estado.aclaracion_pendiente == {"tipo": "comparacion", "tema": "ram"}

        gestor2 = gestor_con({"con el disco duro": seguro("definicion")})
        gestor2.base = gestor.base
        respuesta = gestor2.responder("con el disco duro", estado)
        assert respuesta.debug["regla"] == "R2"
        assert estado.aclaracion_pendiente is None

    def test_un_par_que_no_existe_lo_dice_y_sugiere(self):
        gestor = gestor_con({"diferencia entre el bit y la nube": seguro("diferencias")})
        estado = EstadoConversacion()
        respuesta = gestor.responder("diferencia entre el bit y la nube", estado)
        assert respuesta.debug["regla"] == "R7/R8"
        assert "comparar" in respuesta.texto.lower()

    def test_nunca_compara_un_tema_consigo_mismo(self):
        gestor = gestor_con({"y la ram, en que se diferencia": seguro("diferencias")})
        estado = EstadoConversacion(tema_actual="ram", tema_anterior=None)
        respuesta = gestor.responder("y la ram, en que se diferencia", estado)
        assert estado.aclaracion_pendiente == {"tipo": "comparacion", "tema": "ram"}
        assert respuesta.debug["regla"] == "R7"


class TestR8SinContenido:
    def test_lo_dice_y_ofrece_lo_que_si_tiene(self):
        # La GPU no tiene entrada de historia en respuestas.json.
        gestor = gestor_con({"su historia": seguro("historia")})
        estado = EstadoConversacion(tema_actual="gpu")
        respuesta = gestor.responder("su historia", estado)
        assert respuesta.debug["regla"] == "R8"
        assert "definición" in respuesta.texto

    def test_no_se_guarda_como_ultima_intencion(self):
        # El bot no llego a contestarla: heredarla en el turno siguiente
        # arrastraria una pregunta que nunca tuvo respuesta.
        gestor = gestor_con({"su historia": seguro("historia")})
        estado = EstadoConversacion(tema_actual="gpu", ultima_intencion="definicion")
        gestor.responder("su historia", estado)
        assert estado.ultima_intencion == "definicion"


class TestR9Sociales:
    @pytest.mark.parametrize(
        "intencion", ["saludo", "despedida", "agradecimiento", "capacidades", "sobre_el_bot"]
    )
    def test_responden_desde_generales(self, intencion):
        gestor = gestor_con({"mensaje": seguro(intencion)})
        estado = EstadoConversacion()
        respuesta = gestor.responder("mensaje", estado)
        assert respuesta.debug["regla"] == "R9"
        assert len(respuesta.texto) > 20

    def test_no_cambian_el_tema_actual(self):
        gestor = gestor_con({"gracias": seguro("agradecimiento")})
        estado = EstadoConversacion(tema_actual="cpu", ultima_intencion="definicion")
        gestor.responder("gracias", estado)
        assert estado.tema_actual == "cpu"
        assert estado.ultima_intencion == "definicion"


class TestEstado:
    def test_el_mismo_tema_repetido_no_pisa_el_anterior(self):
        # Si lo pisara, "en que se diferencian?" compararia la RAM consigo misma.
        estado = EstadoConversacion()
        estado.fijar_tema("cpu")
        estado.fijar_tema("ram")
        estado.fijar_tema("ram")
        assert (estado.tema_actual, estado.tema_anterior) == ("ram", "cpu")

    def test_el_historial_guarda_la_regla_de_cada_turno(self):
        gestor = gestor_con({"hola": seguro("saludo")})
        estado = EstadoConversacion()
        gestor.responder("hola", estado)
        assert estado.historial[-1].regla == "R9"
        assert estado.historial[-1].intencion == "saludo"

    def test_el_debug_trae_todo_lo_necesario_para_explicar_la_respuesta(self):
        gestor = gestor_con({"que es la ram": seguro("definicion")})
        respuesta = gestor.responder("que es la ram", EstadoConversacion())
        for clave in [
            "intencion", "probabilidad", "segunda_intencion", "margen", "umbral",
            "temas_detectados", "regla", "estado",
        ]:
            assert clave in respuesta.debug


class TestNoRepeticion:
    def test_no_repite_la_misma_variante_en_turnos_seguidos(self):
        gestor = gestor_con({"que es la ram": seguro("definicion")})
        estado = EstadoConversacion()
        textos = [gestor.responder("que es la ram", estado).texto for _ in range(3)]
        assert len(set(textos)) == 3  # hay 3 variantes y se usan las 3
