"""Pruebas del preprocesamiento de texto."""

import pandas as pd
import pytest

from src.config import RUTA_TRAIN
from src.nlp.preprocesamiento import normalizar, tokenizar
from src.nlp.stopwords_es import PALABRAS_PROTEGIDAS, STOPWORDS_ES


class TestNormalizar:
    def test_pasa_a_minusculas(self):
        assert normalizar("MEMORIA RAM") == "memoria ram"

    def test_quita_acentos(self):
        assert normalizar("computación cuántica") == "computacion cuantica"
        assert normalizar("¿Qué más?") == "que mas"

    def test_conserva_la_enie(self):
        # Critico: sin esto "año" y "ano" serian la misma palabra.
        assert normalizar("el año de la niña") == "el año de la niña"
        assert "ñ" in normalizar("mañana")

    def test_quita_signos_de_interrogacion_y_admiracion(self):
        assert normalizar("¿qué es?") == "que es"
        assert normalizar("¡hola!") == "hola"

    def test_quita_puntuacion_variada(self):
        assert normalizar("hola, ¿qué tal? bien... gracias;") == "hola que tal bien gracias"

    def test_colapsa_espacios(self):
        assert normalizar("   hola    mundo   ") == "hola mundo"

    def test_texto_vacio(self):
        assert normalizar("") == ""
        assert normalizar("   ") == ""

    def test_es_idempotente(self):
        # Normalizar dos veces debe dar lo mismo que una. El tokenizador
        # depende de esto, porque vuelve a normalizar por seguridad.
        for texto in ["¿Qué es la RAM?", "El AÑO 2026", "hola"]:
            una = normalizar(texto)
            assert normalizar(una) == una

    def test_conserva_numeros(self):
        assert normalizar("RAM de 16 GB") == "ram de 16 gb"


class TestTokenizar:
    def test_quita_palabras_vacias(self):
        assert tokenizar("¿qué es la memoria RAM?") == ["que", "memoria", "ram"]

    def test_conserva_interrogativas(self):
        # Son la señal principal de la intencion.
        for palabra in ["que", "como", "cuando", "quien", "cual", "cuales", "donde"]:
            assert palabra in tokenizar(f"{palabra} es esto"), palabra

    def test_conserva_para_y_por(self):
        # Sin esto se borra la frontera entre definicion y utilidad.
        assert tokenizar("¿para qué sirve la GPU?") == ["para", "que", "sirve", "gpu"]
        assert "por" in tokenizar("¿por qué es importante?")

    def test_separa_definicion_de_utilidad(self):
        # Las dos clases que mas se confunden deben producir tokens distintos.
        definicion = tokenizar("¿qué es la GPU?")
        utilidad = tokenizar("¿para qué sirve la GPU?")
        assert definicion != utilidad
        assert set(definicion) != set(utilidad)

    def test_texto_vacio(self):
        assert tokenizar("") == []
        assert tokenizar("   ") == []

    def test_solo_palabras_vacias(self):
        assert tokenizar("de la en el") == []

    def test_normaliza_si_recibe_texto_sin_normalizar(self):
        assert tokenizar("¿CÓMO FUNCIONA?") == ["como", "funciona"]


class TestStopwords:
    def test_ninguna_palabra_protegida_es_stopword(self):
        """La prueba mas importante de este archivo.

        Si alguien agrega "para" o "tipos" a las palabras vacias en una sesion
        futura, el modelo pierde en silencio la capacidad de distinguir
        intenciones y nadie se daria cuenta hasta ver caer el F1. Esta prueba
        lo convierte en un fallo visible.
        """
        colision = STOPWORDS_ES & PALABRAS_PROTEGIDAS
        assert not colision, f"Palabras protegidas marcadas como vacias: {sorted(colision)}"

    def test_stopwords_ya_normalizadas(self):
        # Se comparan contra texto normalizado, asi que deben estar en la
        # misma forma: minusculas y sin acentos.
        for palabra in STOPWORDS_ES:
            assert palabra == normalizar(palabra), f"{palabra!r} no esta normalizada"

    def test_hay_stopwords_basicas(self):
        for palabra in ["el", "la", "de", "en", "es"]:
            assert palabra in STOPWORDS_ES


class TestSobreElDataset:
    """Comprobaciones del preprocesamiento aplicado a train.csv real."""

    @pytest.fixture(scope="class")
    @classmethod
    def frases(cls):
        return pd.read_csv(RUTA_TRAIN).texto.astype(str).tolist()

    def test_ninguna_frase_queda_vacia_al_normalizar(self, frases):
        vacias = [f for f in frases if not normalizar(f)]
        assert not vacias, f"Frases que quedan vacias: {vacias}"

    def test_ninguna_frase_pierde_todos_sus_tokens(self, frases):
        """Una frase sin tokens no aporta nada al TF-IDF de palabras.

        Si esto falla, es que la frase esta hecha solo de palabras vacias y hay
        que reescribirla o quitar la palabra de la lista de vacias.
        """
        sin_tokens = [f for f in frases if not tokenizar(f)]
        assert not sin_tokens, f"Frases sin tokens utiles: {sin_tokens}"
