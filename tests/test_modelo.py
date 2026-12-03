"""Pruebas del clasificador de intenciones (Fase 4).

Se dividen en cuatro grupos:

- la construccion del pipeline y su reproducibilidad,
- la regla de seleccion entre los dos modelos,
- el calculo del umbral de confianza,
- el modelo ya guardado en `modelos/` y su envoltorio `Clasificador`.

Ninguna prueba abre `data/test.csv`; de hecho hay una prueba que comprueba que
el codigo de la Fase 4 no lo menciona siquiera.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline

from src.config import N_PARTICIONES_CV, RANDOM_STATE, RUTA_METADATA, RUTA_PIPELINE
from src.modelo import entrenar as modulo_entrenar
from src.modelo.clasificador import Clasificador
from src.modelo.entrenar import (
    ResultadoModelo,
    barrer_umbral,
    cargar_entrenamiento,
    construir_pipeline,
    elegir_modelo,
    modelos_candidatos,
)


def _resultado(nombre: str, f1: float, log_loss: float) -> ResultadoModelo:
    """Resultado de mentira para probar la regla de seleccion sin entrenar."""
    return ResultadoModelo(
        nombre=nombre,
        mejores_parametros={},
        f1_macro_media=f1,
        f1_macro_desviacion=0.02,
        accuracy_media=f1,
        accuracy_desviacion=0.02,
        log_loss_media=log_loss,
        segundos_entrenamiento=1.0,
    )


class TestPipeline:
    """La representacion numerica y el clasificador van en un solo objeto."""

    def test_el_pipeline_tiene_los_dos_pasos(self):
        pipeline = construir_pipeline(LogisticRegression())
        assert isinstance(pipeline, Pipeline)
        assert list(dict(pipeline.steps)) == ["caracteristicas", "clasificador"]

    def test_las_caracteristicas_son_un_featureunion_de_palabras_y_caracteres(self):
        union = construir_pipeline(LogisticRegression()).named_steps["caracteristicas"]
        assert isinstance(union, FeatureUnion)
        assert [nombre for nombre, _ in union.transformer_list] == [
            "palabras",
            "caracteres",
        ]

    def test_los_dos_modelos_candidatos_estan_declarados(self):
        candidatos = modelos_candidatos()
        assert set(candidatos) == {"regresion_logistica", "svm_lineal_calibrada"}

    def test_las_rejillas_son_las_de_la_especificacion(self):
        candidatos = modelos_candidatos()
        assert candidatos["regresion_logistica"][1]["clasificador__C"] == [0.1, 1, 10, 100]
        assert candidatos["svm_lineal_calibrada"][1]["clasificador__estimator__C"] == [
            0.01,
            0.1,
            1,
            10,
        ]

    def test_la_rejilla_de_representacion_permite_apagar_los_caracteres(self):
        # "drop" es como scikit-learn desactiva un transformador de un
        # FeatureUnion: asi la busqueda decide con datos si aportan algo.
        valores = modulo_entrenar.REJILLA_REPRESENTACION["caracteristicas__caracteres"]
        assert "drop" in valores
        assert modulo_entrenar.REJILLA_REPRESENTACION[
            "caracteristicas__palabras__min_df"
        ] == [1, 2]

    def test_dos_ajustes_con_la_misma_semilla_dan_lo_mismo(self):
        textos, etiquetas = cargar_entrenamiento()
        muestra, muestra_etiquetas = textos[:160], etiquetas[:160]
        primero = construir_pipeline(
            LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)
        ).fit(muestra, muestra_etiquetas)
        segundo = construir_pipeline(
            LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)
        ).fit(muestra, muestra_etiquetas)
        np.testing.assert_allclose(
            primero.predict_proba(muestra), segundo.predict_proba(muestra)
        )


class TestSeleccion:
    """La regla de desempate no es una preferencia: esta escrita y se prueba."""

    def test_gana_el_mejor_f1_cuando_la_diferencia_es_clara(self):
        ganador, motivo = elegir_modelo(
            [_resultado("a", 0.80, 2.0), _resultado("b", 0.70, 0.5)]
        )
        assert ganador.nombre == "a"
        assert "F1 macro" in motivo

    def test_en_empate_tecnico_gana_el_de_mejor_calibracion(self):
        # Diferencia de 0.005 < 0.01: se desempata por log-loss, porque el
        # umbral de confianza depende de las probabilidades.
        ganador, motivo = elegir_modelo(
            [_resultado("a", 0.805, 2.0), _resultado("b", 0.800, 0.5)]
        )
        assert ganador.nombre == "b"
        assert "log-loss" in motivo


class TestUmbral:
    """El umbral se calcula con train; test.csv no interviene."""

    @pytest.fixture(scope="class")
    @classmethod
    def barrido(cls):
        textos, etiquetas = cargar_entrenamiento()
        pipeline = construir_pipeline(
            LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)
        )
        particiones = StratifiedKFold(
            n_splits=N_PARTICIONES_CV, shuffle=True, random_state=RANDOM_STATE
        )
        return barrer_umbral(pipeline, textos, etiquetas, particiones)

    def test_la_curva_cubre_toda_la_rejilla(self, barrido):
        curva, _, _ = barrido
        assert len(curva) == len(modulo_entrenar.REJILLA_UMBRAL)
        assert all(0.0 <= valor <= 1.0 for valor in curva.values())

    def test_un_umbral_altisimo_destruye_el_f1(self, barrido):
        # Con tau = 0.95 casi todo cae por debajo del umbral: el bot pediria
        # aclaracion siempre. Es la comprobacion de que el barrido mide algo.
        curva, _, _ = barrido
        assert curva[0.95] < curva[0.30]

    def test_el_umbral_devuelto_es_usable(self, barrido):
        _, tau, extremo = barrido
        if extremo:
            assert tau == modulo_entrenar.UMBRAL_CONFIANZA
        else:
            minimo, maximo = modulo_entrenar.RANGO_UMBRAL_ACEPTABLE
            assert minimo <= tau <= maximo


class TestModeloGuardado:
    """El pipeline versionado en el repositorio tiene que servir tal cual."""

    @pytest.fixture(scope="class")
    @classmethod
    def clasificador(cls):
        if not RUTA_PIPELINE.exists():
            pytest.skip("Falta modelos/pipeline.joblib: ejecuta src.modelo.entrenar")
        return Clasificador()

    @pytest.fixture(scope="class")
    @classmethod
    def metadata(cls):
        if not RUTA_METADATA.exists():
            pytest.skip("Falta modelos/metadata.json")
        return json.loads(RUTA_METADATA.read_text(encoding="utf-8"))

    def test_conoce_las_dieciseis_intenciones(self, clasificador):
        _, etiquetas = cargar_entrenamiento()
        assert sorted(clasificador.clases) == sorted(set(etiquetas))
        assert len(clasificador.clases) == 16

    def test_las_probabilidades_suman_uno(self, clasificador):
        prediccion = clasificador.clasificar("¿que es un sistema operativo?")
        assert abs(sum(prediccion.probabilidades.values()) - 1.0) < 1e-6

    def test_la_primera_es_la_mas_probable(self, clasificador):
        prediccion = clasificador.clasificar("¿para que sirve la tarjeta madre?")
        assert prediccion.probabilidad >= prediccion.probabilidad_segunda
        assert prediccion.intencion != prediccion.segunda

    def test_las_banderas_coinciden_con_los_umbrales(self, clasificador):
        for mensaje in ["hola", "¿que es el software?", "asdf qwerty zxcv"]:
            prediccion = clasificador.clasificar(mensaje)
            assert prediccion.baja_confianza == (
                prediccion.probabilidad < clasificador.umbral
            )
            assert prediccion.ambigua == (
                prediccion.margen < clasificador.margen_ambiguedad
            )

    def test_acierta_en_frases_claras_que_no_estan_en_train(self, clasificador):
        # No son una evaluacion: son una comprobacion de humo de que el modelo
        # guardado no esta roto. La evaluacion real es la Fase 7, sobre test.csv.
        textos, _ = cargar_entrenamiento()
        casos = {
            "¿que es exactamente la memoria RAM?": "definicion",
            "¿para que me sirve una tarjeta grafica?": "utilidad",
            "que tal, buenas tardes": "saludo",
            "¿tu eres ChatGPT?": "sobre_el_bot",
        }
        for mensaje, esperada in casos.items():
            assert mensaje not in textos, f"{mensaje!r} esta en train.csv"
            assert clasificador.clasificar(mensaje).intencion == esperada

    def test_el_clasificador_lee_el_umbral_de_la_metadata(self, clasificador, metadata):
        assert clasificador.umbral == metadata["umbral_confianza"]
        assert clasificador.margen_ambiguedad == metadata["margen_ambiguedad"]

    def test_la_metadata_tiene_lo_que_pide_la_especificacion(self, metadata):
        requeridas = {
            "modelo_elegido",
            "hiperparametros",
            "umbral_confianza",
            "margen_ambiguedad",
            "validacion_cruzada",
            "modelos_comparados",
            "versiones",
            "fecha",
        }
        assert requeridas <= set(metadata)
        assert len(metadata["modelos_comparados"]) == 2
        assert metadata["validacion_cruzada"]["random_state"] == RANDOM_STATE
        assert {"python", "scikit-learn"} <= set(metadata["versiones"])

    def test_el_modelo_elegido_es_uno_de_los_comparados(self, metadata):
        nombres = {m["nombre"] for m in metadata["modelos_comparados"]}
        assert metadata["modelo_elegido"] in nombres


class TestSinFugaDeDatos:
    """Regla 1 de CLAUDE.md, comprobada sobre el propio codigo fuente."""

    def test_el_entrenamiento_no_menciona_test_csv(self):
        from pathlib import Path

        for archivo in ["entrenar.py", "clasificador.py"]:
            fuente = (Path(modulo_entrenar.__file__).parent / archivo).read_text(
                encoding="utf-8"
            )
            # Solo puede aparecer dentro de comentarios que expliquen que NO se usa.
            codigo = "\n".join(
                linea for linea in fuente.split("\n") if not linea.strip().startswith("#")
            )
            assert "RUTA_TEST" not in codigo
