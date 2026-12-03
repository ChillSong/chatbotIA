"""Pruebas de la base de conocimiento.

Dos grupos distintos:

- `TestIntegridad...`: valida el CONTENIDO de los JSON contra los minimos que
  pide la especificacion. Son las pruebas que fallan si alguien agrega un tema
  a medias o escribe una respuesta de una sola oracion.
- `TestConsultas`: valida el COMPORTAMIENTO de la clase BaseConocimiento.
"""

import json
import re

import pytest

from src.config import (
    RUTA_COMPARACIONES,
    RUTA_GENERALES,
    RUTA_RESPUESTAS,
    RUTA_TEMAS,
)
from src.conocimiento.base import (
    INTENCIONES_DE_CONTENIDO,
    NOMBRE_INTENCION,
    BaseConocimiento,
    RegistroDeUso,
)

GENERALES_OBLIGATORIAS = {
    "saludo", "despedida", "agradecimiento", "capacidades", "sobre_el_bot",
    "reiniciar", "fuera_dominio", "aclaracion_tema", "aclaracion_intencion",
    "sin_contenido", "dato_curioso_general",
}

MINIMO_VARIANTES = 3
MINIMO_INTENCIONES_POR_TEMA = 3  # definicion + 2 mas
MINIMO_COMPARACIONES = 10


@pytest.fixture(scope="module")
def base():
    return BaseConocimiento()


@pytest.fixture(scope="module")
def temas():
    with open(RUTA_TEMAS, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def respuestas():
    with open(RUTA_RESPUESTAS, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def comparaciones():
    with open(RUTA_COMPARACIONES, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def generales():
    with open(RUTA_GENERALES, encoding="utf-8") as f:
        return json.load(f)


class TestIntegridadRespuestas:
    def test_todos_los_temas_tienen_respuestas(self, temas, respuestas):
        faltantes = set(temas) - set(respuestas)
        assert not faltantes, f"Temas sin respuestas: {sorted(faltantes)}"

    def test_no_hay_respuestas_de_temas_inexistentes(self, temas, respuestas):
        """Una respuesta de un tema que no esta en temas.json es inalcanzable.

        El detector nunca produciria ese id, asi que la respuesta seria codigo
        muerto y nadie se daria cuenta.
        """
        sobrantes = set(respuestas) - set(temas)
        assert not sobrantes, f"Respuestas sin tema: {sorted(sobrantes)}"

    def test_cada_tema_tiene_definicion(self, respuestas):
        sin_definicion = [t for t, v in respuestas.items() if "definicion" not in v]
        assert not sin_definicion, f"Temas sin definicion: {sin_definicion}"

    def test_cada_tema_tiene_al_menos_tres_intenciones(self, respuestas):
        pocas = {t: len(v) for t, v in respuestas.items() if len(v) < MINIMO_INTENCIONES_POR_TEMA}
        assert not pocas, f"Temas con menos de {MINIMO_INTENCIONES_POR_TEMA} intenciones: {pocas}"

    def test_todas_las_intenciones_son_validas(self, respuestas):
        """Una clave mal escrita produce contenido que el gestor nunca usara.

        El clasificador solo puede devolver una de las 16 intenciones, asi que
        una clave como "diferencias_con_este_bot" seria inalcanzable.
        """
        invalidas = {}
        for tema, intenciones in respuestas.items():
            malas = set(intenciones) - set(INTENCIONES_DE_CONTENIDO)
            if malas:
                invalidas[tema] = sorted(malas)
        assert not invalidas, f"Intenciones no validas: {invalidas}"

    def test_tres_variantes_por_combinacion(self, respuestas):
        mal = {}
        for tema, intenciones in respuestas.items():
            for intencion, variantes in intenciones.items():
                if len(variantes) != MINIMO_VARIANTES:
                    mal[f"{tema}.{intencion}"] = len(variantes)
        assert not mal, f"Combinaciones sin {MINIMO_VARIANTES} variantes: {mal}"

    def test_las_variantes_no_se_repiten_entre_si(self, respuestas):
        """Tres variantes identicas no son tres variantes."""
        repetidas = []
        for tema, intenciones in respuestas.items():
            for intencion, variantes in intenciones.items():
                if len(set(variantes)) != len(variantes):
                    repetidas.append(f"{tema}.{intencion}")
        assert not repetidas, f"Variantes duplicadas en: {repetidas}"

    def test_longitud_de_las_respuestas(self, respuestas, comparaciones):
        """Las respuestas deben ser sustanciales sin ser un muro de texto.

        La especificacion lo pide como "de 2 a 4 oraciones". Aqui se mide
        tambien en palabras, y por un motivo concreto: las respuestas de
        `tipos` y de `ejemplos` son enumeraciones, y en español natural una
        enumeracion es UNA oracion larga. Partirla para cumplir la letra de la
        regla produce frases peores ("Hay tres tipos. Son A, B y C."), asi que
        se cumple el proposito (ni escueta ni abrumadora) en lugar de la letra.

        Rango aceptado: de 1 a 5 oraciones y de 22 a 75 palabras. El limite de
        palabras es el que de verdad protege de los dos extremos.
        """
        problemas = []
        colecciones = [("respuestas", respuestas), ("comparaciones", comparaciones)]
        for nombre, coleccion in colecciones:
            for clave, contenido in coleccion.items():
                grupos = contenido.items() if isinstance(contenido, dict) else [("", contenido)]
                for sub, variantes in grupos:
                    for i, texto in enumerate(variantes):
                        limpio = texto.replace("[VERIFICAR]", "")
                        oraciones = [s for s in re.split(r"[.!?]+", limpio) if s.strip()]
                        palabras = len(limpio.split())
                        etiqueta = f"{nombre}:{clave}.{sub}[{i}]"
                        if not 1 <= len(oraciones) <= 5:
                            problemas.append(f"{etiqueta}: {len(oraciones)} oraciones")
                        if not 22 <= palabras <= 75:
                            problemas.append(f"{etiqueta}: {palabras} palabras")
        assert not problemas, "Respuestas fuera de rango:\n" + "\n".join(problemas)

    def test_actualidad_lleva_referencia_temporal(self, respuestas):
        """Regla del proyecto: las respuestas de actualidad se fechan.

        Sin fecha, una afirmacion sobre el estado del arte envejece sin que
        nadie lo note y el bot acaba afirmando cosas falsas con seguridad.
        """
        sin_fecha = []
        for tema, intenciones in respuestas.items():
            for i, texto in enumerate(intenciones.get("actualidad", [])):
                if not re.search(r"\b(20\d\d|finales de|principios de|actualmente|hoy)\b", texto, re.I):
                    sin_fecha.append(f"{tema}.actualidad[{i}]")
        assert not sin_fecha, f"Respuestas de actualidad sin referencia temporal: {sin_fecha}"

    def test_actualidad_marcada_para_verificar(self, respuestas):
        """Toda afirmacion sobre el presente la revisa un humano con fuentes."""
        sin_marca = []
        for tema, intenciones in respuestas.items():
            for i, texto in enumerate(intenciones.get("actualidad", [])):
                if "[VERIFICAR]" not in texto:
                    sin_marca.append(f"{tema}.actualidad[{i}]")
        assert not sin_marca, f"Respuestas de actualidad sin [VERIFICAR]: {sin_marca}"

    def test_los_anios_concretos_estan_marcados(self, respuestas, comparaciones):
        """Cualquier año concreto es un dato verificable.

        No comprueba que el dato sea correcto (eso lo hace una persona con
        fuentes), solo que este marcado para que alguien lo revise.
        """
        sin_marca = []
        for nombre, coleccion in (("respuestas", respuestas), ("comparaciones", comparaciones)):
            for clave, contenido in coleccion.items():
                grupos = contenido.items() if isinstance(contenido, dict) else [("", contenido)]
                for sub, variantes in grupos:
                    for i, texto in enumerate(variantes):
                        if re.search(r"\b1[6-9]\d\d\b|\b20[0-2]\d\b", texto) and "[VERIFICAR]" not in texto:
                            sin_marca.append(f"{nombre}:{clave}.{sub}[{i}]")
        assert not sin_marca, f"Textos con año concreto y sin [VERIFICAR]: {sin_marca}"


class TestIntegridadComparaciones:
    def test_hay_al_menos_diez(self, comparaciones):
        assert len(comparaciones) >= MINIMO_COMPARACIONES

    def test_claves_ordenadas_alfabeticamente(self, comparaciones):
        """Si la clave no esta ordenada, la comparacion es inalcanzable.

        `clave_par()` siempre ordena los dos ids, asi que una clave guardada
        como "ram|almacenamiento" nunca se encontraria.
        """
        mal = [k for k in comparaciones if k.split("|") != sorted(k.split("|"))]
        assert not mal, f"Claves sin ordenar: {mal}"

    def test_las_claves_tienen_exactamente_dos_temas(self, comparaciones):
        mal = [k for k in comparaciones if len(k.split("|")) != 2]
        assert not mal, f"Claves que no son pares: {mal}"

    def test_los_temas_comparados_existen(self, comparaciones, temas):
        desconocidos = set()
        for clave in comparaciones:
            for id_tema in clave.split("|"):
                if id_tema not in temas:
                    desconocidos.add(id_tema)
        assert not desconocidos, f"Temas inexistentes en comparaciones: {sorted(desconocidos)}"

    def test_no_se_compara_un_tema_consigo_mismo(self, comparaciones):
        mal = [k for k in comparaciones if len(set(k.split("|"))) == 1]
        assert not mal, f"Comparaciones de un tema consigo mismo: {mal}"

    def test_tres_variantes_por_comparacion(self, comparaciones):
        mal = {k: len(v) for k, v in comparaciones.items() if len(v) != MINIMO_VARIANTES}
        assert not mal, f"Comparaciones sin {MINIMO_VARIANTES} variantes: {mal}"


class TestIntegridadGenerales:
    def test_estan_todas_las_claves_obligatorias(self, generales):
        faltantes = GENERALES_OBLIGATORIAS - set(generales)
        assert not faltantes, f"Claves obligatorias faltantes: {sorted(faltantes)}"

    def test_tres_variantes_minimo(self, generales):
        pocas = {k: len(v) for k, v in generales.items() if len(v) < MINIMO_VARIANTES}
        assert not pocas, f"Claves con menos de {MINIMO_VARIANTES} variantes: {pocas}"

    def test_las_plantillas_usan_solo_marcas_conocidas(self, generales):
        """Una marca desconocida reventaria en tiempo de ejecucion.

        `general()` llama a str.format, asi que {tama} en lugar de {tema}
        lanzaria KeyError justo cuando el usuario escribe el mensaje.
        """
        permitidas = {"tema", "opcion1", "opcion2", "sugerencias"}
        desconocidas = {}
        for clave, variantes in generales.items():
            for i, texto in enumerate(variantes):
                marcas = set(re.findall(r"\{(\w+)\}", texto))
                malas = marcas - permitidas
                if malas:
                    desconocidas[f"{clave}[{i}]"] = sorted(malas)
        assert not desconocidas, f"Marcas de plantilla desconocidas: {desconocidas}"

    def test_sobre_el_bot_explica_que_no_es_un_llm(self, generales):
        """Es la respuesta clave de la demo: debe negar ser un modelo de lenguaje."""
        texto = " ".join(generales["sobre_el_bot"]).lower()
        assert "clasificador" in texto
        assert "modelo de lenguaje" in texto or "llm" in texto


class TestConsultas:
    def test_tiene_detecta_lo_que_existe_y_lo_que_no(self, base):
        assert base.tiene("ram", "definicion")
        assert not base.tiene("ram", "actualidad")
        assert not base.tiene("tema_inventado", "definicion")

    def test_intenciones_de_respeta_el_orden_didactico(self, base):
        """La definicion siempre va primero, sin importar el orden del JSON."""
        for id_tema in base.temas:
            intenciones = base.intenciones_de(id_tema)
            if intenciones:
                assert intenciones[0] == "definicion", id_tema
            posiciones = [INTENCIONES_DE_CONTENIDO.index(i) for i in intenciones]
            assert posiciones == sorted(posiciones), id_tema

    def test_responder_devuelve_una_variante_real(self, base, respuestas):
        texto = base.responder("cpu", "definicion")
        assert texto in respuestas["cpu"]["definicion"]

    def test_responder_devuelve_none_si_no_existe(self, base):
        assert base.responder("ram", "actualidad") is None
        assert base.responder("inexistente", "definicion") is None

    def test_no_repite_variante_consecutiva(self, base):
        """Con 3 variantes y memoria de 2, tres llamadas dan tres distintas."""
        registro = RegistroDeUso()
        obtenidas = [base.responder("cpu", "definicion", registro) for _ in range(3)]
        assert len(set(obtenidas)) == 3

    def test_el_registro_se_reinicia_al_agotar_las_variantes(self, base):
        registro = RegistroDeUso()
        obtenidas = [base.responder("cpu", "definicion", registro) for _ in range(7)]
        assert all(o is not None for o in obtenidas)

    def test_clave_par_es_simetrica(self, base):
        assert base.clave_par("ram", "almacenamiento") == base.clave_par("almacenamiento", "ram")

    def test_comparar_funciona_en_los_dos_ordenes(self, base):
        assert base.comparar("ram", "almacenamiento") is not None
        assert base.comparar("almacenamiento", "ram") is not None

    def test_comparar_devuelve_none_si_el_par_no_existe(self, base):
        assert base.comparar("ram", "eniac") is None

    def test_comparaciones_de_encuentra_los_companeros(self, base):
        companeros = base.comparaciones_de("ram")
        assert "almacenamiento" in companeros
        assert "ram" not in companeros

    def test_general_rellena_las_plantillas(self, base):
        texto = base.general("aclaracion_intencion", tema="la RAM", sugerencias="su definición")
        assert "la RAM" in texto
        assert "{" not in texto

    def test_general_falla_con_clave_inexistente(self, base):
        with pytest.raises(KeyError):
            base.general("clave_que_no_existe")

    def test_general_sin_plantilla_no_falla(self, base):
        for clave in ("saludo", "despedida", "fuera_dominio", "capacidades"):
            assert base.general(clave)

    def test_sugerencias_de_produce_frase_legible(self, base):
        frase = base.sugerencias_de("ram")
        assert " o " in frase
        assert "{" not in frase

    def test_enumerar(self, base):
        assert base.enumerar([]) == ""
        assert base.enumerar(["a"]) == "a"
        assert base.enumerar(["a", "b"]) == "a o b"
        assert base.enumerar(["a", "b", "c"]) == "a, b o c"

    def test_todas_las_intenciones_tienen_nombre_legible(self):
        faltantes = set(INTENCIONES_DE_CONTENIDO) - set(NOMBRE_INTENCION)
        assert not faltantes, f"Intenciones sin nombre legible: {sorted(faltantes)}"

    def test_nombre_tema_devuelve_algo_legible(self, base):
        assert base.nombre_tema("ram") == "memoria RAM"
        assert base.nombre_tema("inexistente") == "inexistente"

    def test_temas_por_bloque_cubre_los_cuatro(self, base):
        bloques = base.temas_por_bloque()
        assert set(bloques) == {"fundamentos", "componentes", "historia", "actualidad"}
        assert sum(len(v) for v in bloques.values()) == len(base.temas)
