"""Pruebas del detector de temas."""

import json

import pandas as pd
import pytest

from src.config import RUTA_TEMAS, RUTA_TRAIN
from src.conocimiento.detector_temas import DetectorTemas
from src.nlp.preprocesamiento import normalizar

BLOQUES_VALIDOS = {"fundamentos", "componentes", "historia", "actualidad"}


@pytest.fixture(scope="module")
def detector():
    return DetectorTemas()


class TestArchivoDeTemas:
    @pytest.fixture(scope="class")
    @classmethod
    def temas(cls):
        with open(RUTA_TEMAS, encoding="utf-8") as archivo:
            return json.load(archivo)

    def test_cada_tema_tiene_los_campos_requeridos(self, temas):
        for id_tema, datos in temas.items():
            assert "nombre" in datos, id_tema
            assert "bloque" in datos, id_tema
            assert "sinonimos" in datos, id_tema
            assert datos["sinonimos"], f"{id_tema} no tiene sinonimos"

    def test_los_bloques_son_los_cuatro_del_dominio(self, temas):
        for id_tema, datos in temas.items():
            assert datos["bloque"] in BLOQUES_VALIDOS, f"{id_tema}: {datos['bloque']}"

    def test_los_cuatro_bloques_estan_representados(self, temas):
        presentes = {d["bloque"] for d in temas.values()}
        assert presentes == BLOQUES_VALIDOS

    def test_ningun_sinonimo_apunta_a_dos_temas(self, temas):
        """Un sinonimo ambiguo haria la deteccion impredecible.

        Si "memoria" estuviera en `ram` y en `almacenamiento`, el tema
        detectado dependeria del orden del diccionario, no del mensaje.
        """
        duenos: dict[str, list[str]] = {}
        for id_tema, datos in temas.items():
            for sinonimo in datos["sinonimos"]:
                duenos.setdefault(normalizar(sinonimo), []).append(id_tema)
        ambiguos = {s: t for s, t in duenos.items() if len(t) > 1}
        assert not ambiguos, f"Sinonimos en mas de un tema: {ambiguos}"

    def test_los_sinonimos_estan_sin_acentos(self, temas):
        """El indice se construye con texto normalizado.

        Dejarlos con acentos funcionaria igual, porque el detector normaliza,
        pero tenerlos ya normalizados hace el JSON mas facil de revisar a mano.
        """
        for id_tema, datos in temas.items():
            for sinonimo in datos["sinonimos"]:
                assert sinonimo == normalizar(sinonimo), f"{id_tema}: {sinonimo!r}"


class TestCoincidenciaExacta:
    def test_detecta_un_tema_simple(self, detector):
        assert detector.ids("¿qué es la memoria RAM?") == ["ram"]

    def test_detecta_por_sinonimo(self, detector):
        assert detector.ids("¿cómo funciona el procesador?") == ["cpu"]
        assert detector.ids("¿qué es la placa madre?") == ["tarjeta_madre"]
        assert detector.ids("háblame del machine learning") == ["aprendizaje_automatico"]

    def test_detecta_dos_temas_en_orden_de_aparicion(self, detector):
        assert detector.ids("diferencia entre RAM y disco duro") == ["ram", "almacenamiento"]
        assert detector.ids("diferencia entre disco duro y RAM") == ["almacenamiento", "ram"]

    def test_gana_el_sinonimo_mas_largo(self, detector):
        """"tarjeta grafica" debe ganarle a "grafica"; ambos son sinonimos."""
        assert detector.ids("¿qué es la tarjeta gráfica?") == ["gpu"]
        # "memoria ram" debe dar ram, no quedarse en el generico "memoria"
        assert detector.ids("la memoria ram") == ["ram"]

    def test_no_coincide_dentro_de_otra_palabra(self, detector):
        """"so" es sinonimo de sistema operativo, pero no debe coincidir
        dentro de "software"."""
        assert detector.ids("¿qué es el software?") == ["software"]

    def test_no_repite_un_tema_mencionado_dos_veces(self, detector):
        assert detector.ids("la RAM, esa memoria ram") == ["ram"]

    def test_mensaje_sin_tema(self, detector):
        assert detector.ids("¿y cómo funciona?") == []
        assert detector.ids("hola") == []
        assert detector.ids("gracias") == []

    def test_mensaje_vacio(self, detector):
        assert detector.ids("") == []
        assert detector.ids("   ") == []

    def test_funciona_sin_acentos_ni_signos(self, detector):
        assert detector.ids("que es la computacion cuantica") == ["computacion_cuantica"]


class TestCoincidenciaAproximada:
    def test_tolera_erratas(self, detector):
        assert detector.ids("como funciona el procesadr") == ["cpu"]

    def test_marca_la_coincidencia_como_no_exacta(self, detector):
        resultado = detector.detectar("como funciona el procesadr")
        assert resultado and resultado[0].exacta is False

    def test_marca_la_coincidencia_exacta_como_exacta(self, detector):
        resultado = detector.detectar("como funciona el procesador")
        assert resultado and resultado[0].exacta is True

    def test_no_inventa_temas_con_palabras_cortas(self, detector):
        """Con tokens de menos de 4 caracteres no se intenta aproximar.

        Sin este limite, "sal" o "mes" coincidirian con cualquier cosa.
        """
        assert detector.ids("dame sal") == []

    def test_no_coincide_con_palabras_realmente_distintas(self, detector):
        assert detector.ids("receta de pozole") == []
        assert detector.ids("quien gano el partido") == []


class TestSobreElDataset:
    """El detector aplicado a train.csv real."""

    @pytest.fixture(scope="class")
    @classmethod
    def datos(cls):
        return pd.read_csv(RUTA_TRAIN)

    def test_todos_los_temas_aparecen_en_el_dataset(self, detector, datos):
        """Si un tema nunca se menciona, el detector no se ejercita con el."""
        vistos = set()
        for texto in datos.texto.astype(str):
            vistos.update(detector.ids(texto))
        faltantes = set(detector.temas) - vistos
        assert not faltantes, f"Temas que no aparecen en train.csv: {sorted(faltantes)}"

    def test_las_intenciones_sociales_casi_no_detectan_tema(self, detector, datos):
        """Un saludo o un reinicio no deberia activar temas del dominio."""
        sociales = datos[datos.intencion.isin(["saludo", "despedida", "reiniciar"])]
        con_tema = [t for t in sociales.texto.astype(str) if detector.ids(t)]
        assert not con_tema, f"Frases sociales con tema detectado: {con_tema}"

    def test_definicion_detecta_tema_casi_siempre(self, detector, datos):
        """`definicion` es la intencion que mas depende del tema.

        Se permite alguna frase sin tema a proposito ("y eso, ¿que es?"), que
        entrena la regla R6 del gestor.
        """
        frases = datos[datos.intencion == "definicion"].texto.astype(str)
        con_tema = sum(1 for t in frases if detector.ids(t))
        assert con_tema / len(frases) >= 0.85
