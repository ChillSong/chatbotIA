"""Gestor de dialogo: decide que responde el bot.

Es la pieza que junta las tres anteriores:

    clasificador  ->  que quiere el usuario (intencion + probabilidades)
    detector      ->  de que habla (temas)
    base          ->  que puede contestarse

Ninguna de las tres sabe de las otras. Este modulo aplica las nueve reglas
R1-R9 de la especificacion, en orden, y la primera que coincide gana. Que las
reglas esten numeradas y ordenadas no es burocracia: hace que cada respuesta
del bot sea explicable ("esto salio por R3") y que se pueda probar una por una.

El gestor no genera texto: lo elige de la base de conocimiento. Por eso el bot
no puede inventarse datos, que es su ventaja honesta frente a un LLM.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.conocimiento.base import INTENCIONES_DE_CONTENIDO, BaseConocimiento
from src.conocimiento.detector_temas import DetectorTemas
from src.dialogo.estado import INTENCIONES_SOCIALES, EstadoConversacion
from src.modelo.clasificador import Clasificador, Prediccion
from src.nlp.preprocesamiento import normalizar, tokenizar

# Palabras con las que el usuario puede nombrar una intencion al responder una
# aclaracion ("la definicion", "mejor un ejemplo"). Solo se usan para resolver
# una pregunta que hizo el bot, nunca para clasificar: la clasificacion es
# siempre trabajo del modelo entrenado.
PALABRAS_DE_INTENCION: dict[str, tuple[str, ...]] = {
    "definicion": ("definicion", "que es", "significa", "concepto"),
    "funcionamiento": ("funciona", "funcionamiento", "trabaja", "opera"),
    "tipos": ("tipos", "clases", "categorias", "variedades"),
    "ejemplos": ("ejemplo", "ejemplos"),
    "diferencias": ("diferencia", "diferencias", "comparar", "comparacion", "distingue"),
    "historia": ("historia", "invento", "origen", "surgio", "nacio", "antes"),
    "utilidad": ("sirve", "utilidad", "usa", "utiliza", "para que"),
    "dato_curioso": ("curioso", "curiosidad", "dato", "sorprendente"),
    "actualidad": ("actualidad", "actual", "hoy", "ahora", "ultimo"),
}


@dataclass
class Respuesta:
    """Lo que el gestor devuelve: el texto y, aparte, como llego a el."""

    texto: str
    debug: dict[str, Any] = field(default_factory=dict)


class GestorDialogo:
    """Aplica las reglas R1-R9 sobre el estado de una conversacion."""

    def __init__(
        self,
        clasificador: Clasificador | None = None,
        detector: DetectorTemas | None = None,
        base: BaseConocimiento | None = None,
    ) -> None:
        # Las tres dependencias se pueden inyectar para las pruebas, pero en
        # uso normal se construyen solas.
        self.clasificador = clasificador or Clasificador()
        self.detector = detector or DetectorTemas()
        self.base = base or BaseConocimiento()

    # ------------------------------------------------------------------
    # Entrada publica
    # ------------------------------------------------------------------

    def responder(self, mensaje: str, estado: EstadoConversacion) -> Respuesta:
        """Devuelve la respuesta del bot a un mensaje, y actualiza el estado."""
        prediccion = self.clasificador.clasificar(mensaje)
        temas = self.detector.ids(mensaje)

        texto, regla, intencion, tema = self._aplicar_reglas(
            mensaje, prediccion, temas, estado
        )

        estado.registrar(mensaje, texto, intencion, tema, regla)
        return Respuesta(
            texto=texto,
            debug={
                "intencion": prediccion.intencion,
                "probabilidad": round(prediccion.probabilidad, 4),
                "segunda_intencion": prediccion.segunda,
                "probabilidad_segunda": round(prediccion.probabilidad_segunda, 4),
                "margen": round(prediccion.margen, 4),
                "umbral": self.clasificador.umbral,
                "baja_confianza": prediccion.baja_confianza,
                "ambigua": prediccion.ambigua,
                "temas_detectados": temas,
                "regla": regla,
                "intencion_aplicada": intencion,
                "tema_aplicado": tema,
                "estado": estado.resumen(),
            },
        )

    # ------------------------------------------------------------------
    # Las nueve reglas, en orden
    # ------------------------------------------------------------------

    def _aplicar_reglas(
        self,
        mensaje: str,
        prediccion: Prediccion,
        temas: list[str],
        estado: EstadoConversacion,
    ) -> tuple[str, str, str, str | None]:
        """Devuelve (texto, regla, intencion aplicada, tema aplicado)."""
        intencion = prediccion.intencion

        # --- R1: reiniciar. Maxima prioridad, incluso con algo pendiente. ---
        if intencion == "reiniciar":
            estado.reiniciar()
            return self.base.general("reiniciar", estado.respuestas_usadas), "R1", intencion, None

        # --- R2: hay una pregunta del bot sin contestar y esto la contesta ---
        if estado.aclaracion_pendiente is not None:
            resuelta = self._resolver_pendiente(mensaje, prediccion, temas, estado)
            if resuelta is not None:
                return resuelta
            # No la resolvio: se descarta la pendiente y el mensaje se trata
            # como un turno normal. Mantenerla produciria un bucle en el que
            # el bot repite la misma pregunta sin avanzar.
            estado.resolver_pendiente()

        # --- R3: elipsis. El usuario SI dijo el tema, pero no que quiere ---
        if temas and estado.ultima_intencion in INTENCIONES_DE_CONTENIDO:
            if prediccion.baja_confianza or self._es_elipsis_pura(mensaje, temas):
                return self._entregar(estado.ultima_intencion, temas[0], estado, "R3")

        # --- R4: poca confianza y no se aplica R3 ---
        if prediccion.baja_confianza:
            tema = temas[0] if temas else estado.tema_actual
            if tema is None:
                return (
                    self.base.general("fuera_dominio", estado.respuestas_usadas),
                    "R4",
                    "fuera_dominio",
                    None,
                )
            estado.fijar_tema(tema)
            estado.dejar_pendiente("intencion", tema=tema)
            texto = self.base.general(
                "aclaracion_intencion",
                estado.respuestas_usadas,
                tema=self.base.nombre_tema(tema),
                sugerencias=self.base.sugerencias_de(tema),
            )
            return texto, "R4", intencion, tema

        # --- R5: dos intenciones de contenido empatadas ---
        if (
            prediccion.ambigua
            and intencion in INTENCIONES_DE_CONTENIDO
            and prediccion.segunda in INTENCIONES_DE_CONTENIDO
        ):
            tema = temas[0] if temas else estado.tema_actual
            if tema is not None:
                estado.fijar_tema(tema)
            opciones = [intencion, prediccion.segunda]
            estado.dejar_pendiente("opciones", tema=tema, opciones=opciones)
            texto = self.base.general(
                "aclaracion_opciones",
                estado.respuestas_usadas,
                opcion1=self.base.nombre_de_intencion(intencion),
                opcion2=self.base.nombre_de_intencion(prediccion.segunda),
                tema=self.base.nombre_tema(tema) if tema else "",
            )
            return texto, "R5", intencion, tema

        # --- R7: diferencias. Va antes que R6 porque necesita DOS temas ---
        # (R6 la mandaria a buscar uno solo y la comparacion quedaria coja).
        if intencion == "diferencias":
            return self._comparar(temas, estado)

        # --- R6: intencion de contenido; falta el tema -> contexto ---
        if intencion in INTENCIONES_DE_CONTENIDO:
            tema = temas[0] if temas else estado.tema_actual
            if tema is None:
                # Un dato curioso no necesita tema: hay uno general.
                if intencion == "dato_curioso":
                    estado.ultima_intencion = intencion
                    return (
                        self.base.general("dato_curioso_general", estado.respuestas_usadas),
                        "R6",
                        intencion,
                        None,
                    )
                estado.dejar_pendiente("tema", intencion=intencion)
                return (
                    self.base.general("aclaracion_tema", estado.respuestas_usadas),
                    "R6",
                    intencion,
                    None,
                )
            # R8 se decide dentro de _entregar: si la combinacion no existe.
            return self._entregar(intencion, tema, estado, "R6")

        # --- R9: intenciones sociales. No tocan tema_actual ---
        if intencion in INTENCIONES_SOCIALES:
            return (
                self.base.general(intencion, estado.respuestas_usadas),
                "R9",
                intencion,
                None,
            )

        # Queda `fuera_dominio`, que el clasificador reconocio con confianza.
        return (
            self.base.general("fuera_dominio", estado.respuestas_usadas),
            "R9",
            intencion,
            None,
        )

    # ------------------------------------------------------------------
    # R3: deteccion de elipsis
    # ------------------------------------------------------------------

    def _es_elipsis_pura(self, mensaje: str, temas: list[str]) -> bool:
        """True si el mensaje no dice nada mas que un tema ("y la RAM?").

        La especificacion dispara la elipsis con la baja confianza, dando por
        hecho que un mensaje asi deja al clasificador sin senal. En la practica
        no siempre pasa: "y la RAM?" se clasifica como `diferencias` con 0.42,
        porque train.csv contiene varias elipsis de comparacion que empiezan
        igual ("y en que se diferencian?"). El modelo esta seguro y equivocado,
        y el umbral no lo atrapa.

        Esta comprobacion lo resuelve sin tocar el modelo: si al quitar las
        stopwords el mensaje se queda **solo** con las palabras del tema, el
        usuario no ha dicho que quiere saber, asi que lo unico razonable es
        heredar la intencion del turno anterior.

        Es deliberadamente estricta. "hablemos de la GPU" deja el token
        "hablemos" y no cuenta como elipsis: ahi si hay un verbo que el
        clasificador puede aprovechar.
        """
        palabras_del_tema: set[str] = set()
        for id_tema in temas:
            for sinonimo in self.detector.temas[id_tema]["sinonimos"]:
                palabras_del_tema.update(normalizar(sinonimo).split())

        sobrantes = [
            token for token in tokenizar(mensaje) if token not in palabras_del_tema
        ]
        return not sobrantes

    # ------------------------------------------------------------------
    # R2: resolver lo que quedo pendiente
    # ------------------------------------------------------------------

    def _resolver_pendiente(
        self,
        mensaje: str,
        prediccion: Prediccion,
        temas: list[str],
        estado: EstadoConversacion,
    ) -> tuple[str, str, str, str | None] | None:
        """Intenta completar la accion pendiente. None si el mensaje no la resuelve."""
        pendiente = estado.aclaracion_pendiente or {}
        tipo = pendiente.get("tipo")

        if tipo == "tema":
            # El bot pregunto de que tema. Vale cualquier tema reconocido,
            # salvo que el clasificador diga con confianza que el mensaje no
            # es una peticion de contenido: "cuanto cuesta un procesador?"
            # menciona la CPU pero es fuera de dominio, no la respuesta a la
            # pregunta del bot.
            if not temas or not self._puede_completar(prediccion, mensaje, temas):
                return None
            estado.resolver_pendiente()
            intencion = pendiente["intencion"]
            if intencion == "diferencias":
                return self._comparar(temas, estado, regla="R2")
            return self._entregar(intencion, temas[0], estado, "R2")

        if tipo in ("intencion", "opciones"):
            # "y la RAM?" no contesta "que quieres saber de la CPU?": cambia de
            # tema. Se deja sin resolver para que lo recoja la elipsis (R3).
            if temas and self._es_elipsis_pura(mensaje, temas):
                if temas[0] != pendiente.get("tema"):
                    return None
            opciones = pendiente.get("opciones")
            elegida = self._intencion_elegida(mensaje, prediccion, opciones)
            tema = pendiente.get("tema") or (temas[0] if temas else estado.tema_actual)
            if elegida is None or tema is None:
                return None
            estado.resolver_pendiente()
            if elegida == "diferencias":
                return self._comparar(temas or [tema], estado, regla="R2")
            return self._entregar(elegida, tema, estado, "R2")

        if tipo == "comparacion":
            if not temas or not self._puede_completar(prediccion, mensaje, temas):
                return None
            estado.resolver_pendiente()
            return self._comparar([pendiente["tema"], temas[0]], estado, regla="R2")

        return None

    def _puede_completar(
        self, prediccion: Prediccion, mensaje: str, temas: list[str]
    ) -> bool:
        """True si el mensaje puede estar contestando a la pregunta del bot.

        Se acepta en tres casos:

        - el mensaje no es mas que un tema ("del procesador"), que es la forma
          natural de contestar "de que tema?";
        - el clasificador no esta seguro, que es lo normal en una respuesta de
          dos palabras;
        - el clasificador ve una peticion de contenido.

        Se rechaza lo demas: "cuanto cuesta un procesador bueno?" menciona la
        CPU, pero el clasificador lo reconoce con confianza como fuera de
        dominio y no es la respuesta a la pregunta del bot.
        """
        return (
            self._es_elipsis_pura(mensaje, temas)
            or prediccion.baja_confianza
            or prediccion.intencion in INTENCIONES_DE_CONTENIDO
        )

    def _intencion_elegida(
        self,
        mensaje: str,
        prediccion: Prediccion,
        opciones: list[str] | None,
    ) -> str | None:
        """Que intencion eligio el usuario al contestar una aclaracion.

        Primero se mira lo que escribio literalmente ("la definicion"), porque
        una respuesta de dos palabras es muy poco texto para que el
        clasificador acierte. Si no nombro ninguna, se acepta lo que diga el
        clasificador siempre que tenga confianza suficiente.
        """
        normalizado = normalizar(mensaje)
        candidatas = opciones if opciones else list(INTENCIONES_DE_CONTENIDO)

        nombradas = [
            intencion
            for intencion in candidatas
            if any(
                palabra in normalizado
                for palabra in PALABRAS_DE_INTENCION.get(intencion, ())
            )
        ]
        if len(nombradas) == 1:
            return nombradas[0]

        if (
            not prediccion.baja_confianza
            and prediccion.intencion in candidatas
        ):
            return prediccion.intencion
        return None

    # ------------------------------------------------------------------
    # R7: comparaciones
    # ------------------------------------------------------------------

    def _comparar(
        self, temas: list[str], estado: EstadoConversacion, regla: str = "R7"
    ) -> tuple[str, str, str, str | None]:
        """Resuelve una peticion de diferencias con lo que haya de contexto.

        `regla` es la etiqueta con la que se reporta el resultado: "R7" cuando
        la comparacion llega directa, "R2" cuando llega completando una
        aclaracion que el bot habia dejado pendiente. Las ramas que vuelven a
        preguntar siempre se reportan como R7, porque son una pregunta nueva.
        """
        distintos: list[str] = []
        for tema in temas:
            if tema not in distintos:
                distintos.append(tema)

        if len(distintos) >= 2:
            primero, segundo = distintos[0], distintos[1]
        elif len(distintos) == 1:
            primero = distintos[0]
            # El otro sale del contexto, cuidando que no sea el mismo.
            segundo = estado.tema_actual if estado.tema_actual != primero else estado.tema_anterior
        else:
            primero, segundo = estado.tema_anterior, estado.tema_actual

        if primero is None or segundo is None or primero == segundo:
            conocido = primero or segundo
            if conocido is None:
                estado.dejar_pendiente("tema", intencion="diferencias")
                return (
                    self.base.general("aclaracion_tema", estado.respuestas_usadas),
                    "R7",
                    "diferencias",
                    None,
                )
            estado.fijar_tema(conocido)
            estado.dejar_pendiente("comparacion", tema=conocido)
            texto = self.base.general(
                "aclaracion_comparacion",
                estado.respuestas_usadas,
                tema=self.base.nombre_tema(conocido),
            )
            return texto, "R7", "diferencias", conocido

        texto = self.base.comparar(primero, segundo, estado.respuestas_usadas)
        if texto is None:
            # El par no esta en la base: se dice y se ofrece lo que si hay.
            companeros = self.base.comparaciones_de(primero) or self.base.comparaciones_de(
                segundo
            )
            sugerencias = self.base.enumerar(
                [self.base.nombre_tema(t) for t in companeros[:3]]
            )
            texto = self.base.general(
                "sin_comparacion",
                estado.respuestas_usadas,
                tema=self.base.nombre_tema(primero),
                sugerencias=sugerencias,
            )
            regla = f"{regla}/R8"

        estado.fijar_tema(segundo)
        estado.fijar_tema(primero)
        estado.ultima_intencion = "diferencias"
        return texto, regla, "diferencias", primero

    # ------------------------------------------------------------------
    # Entrega de contenido (incluye R8)
    # ------------------------------------------------------------------

    def _entregar(
        self,
        intencion: str,
        id_tema: str,
        estado: EstadoConversacion,
        regla: str,
    ) -> tuple[str, str, str, str | None]:
        """Busca la respuesta tema+intencion; si no existe, aplica R8."""
        texto = self.base.responder(id_tema, intencion, estado.respuestas_usadas)
        estado.fijar_tema(id_tema)

        if texto is None:
            texto = self.base.general(
                "sin_contenido",
                estado.respuestas_usadas,
                tema=self.base.nombre_tema(id_tema),
                sugerencias=self.base.sugerencias_de(id_tema),
            )
            # No se guarda como `ultima_intencion`: el bot no llego a
            # contestarla, asi que heredarla en el turno siguiente seria
            # arrastrar una pregunta que nunca tuvo respuesta.
            return texto, "R8", intencion, id_tema

        estado.ultima_intencion = intencion
        return texto, regla, intencion, id_tema
