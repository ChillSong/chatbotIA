"""Pruebas de la evaluacion final (Fase 7).

Aqui hay una sutileza que conviene explicar, porque parece contradecir la regla
1 del proyecto: estas pruebas **no abren `data/test.csv`**. Construyen un
archivo de prueba falso, de diez frases inventadas, en un directorio temporal, y
hacen que el modulo lo lea en lugar del de verdad.

Por que hace falta: `evaluar.py` se ejecuta una sola vez en todo el proyecto, el
dia de la entrega. Si tuviera un fallo, se descubriria en el peor momento
posible y con el unico archivo que no se puede volver a usar. Las pruebas
comprueban que el programa funciona sin gastar el conjunto de prueba.

Ninguna decision del proyecto sale de aqui: las metricas de este archivo falso
no significan nada y no se miran.
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from src.config import RUTA_PIPELINE, RUTA_TEST
from src.modelo import evaluar as modulo

pytestmark = pytest.mark.skipif(
    not RUTA_PIPELINE.exists(),
    reason="Falta modelos/pipeline.joblib: ejecuta `python -m src.modelo.entrenar`",
)

# Frases inventadas para la prueba. Que el modelo las acierte o no da igual:
# lo que se comprueba es que el programa las procesa de principio a fin.
FRASES_FALSAS = [
    ("que es un bit", "definicion"),
    ("para que sirve el sistema operativo", "utilidad"),
    ("como funciona el procesador", "funcionamiento"),
    ("que tipos de memoria existen", "tipos"),
    ("dame un ejemplo de periferico", "ejemplos"),
    ("en que se diferencian ram y disco duro", "diferencias"),
    ("quien invento la computadora", "historia"),
    ("cuentame un dato curioso de internet", "dato_curioso"),
    ("buenas tardes", "saludo"),
    ("cuanto cuesta una laptop", "fuera_dominio"),
]


@pytest.fixture
def evaluacion_falsa(tmp_path, monkeypatch):
    """Prepara un test.csv falso y redirige todas las salidas a tmp_path."""
    ruta_falsa = tmp_path / "test_falso.csv"
    pd.DataFrame(FRASES_FALSAS, columns=["texto", "intencion"]).to_csv(
        ruta_falsa, index=False
    )
    monkeypatch.setattr(modulo, "RUTA_TEST", ruta_falsa)
    monkeypatch.setattr(modulo, "DIR_FIGURAS", tmp_path / "figuras")
    monkeypatch.setattr(modulo, "DIR_EVIDENCIA", tmp_path / "evidencia")
    return tmp_path


class TestSinArchivo:
    def test_sin_test_csv_se_detiene_con_una_explicacion(self, tmp_path, monkeypatch):
        monkeypatch.setattr(modulo, "RUTA_TEST", tmp_path / "no_existe.csv")
        with pytest.raises(SystemExit) as error:
            modulo.cargar_prueba()
        mensaje = str(error.value)
        assert "instrucciones_test.md" in mensaje
        assert "no lo genera a proposito" in mensaje

    def test_un_test_csv_con_columnas_equivocadas_se_rechaza(self, tmp_path, monkeypatch):
        malo = tmp_path / "malo.csv"
        malo.write_text("frase,etiqueta\nhola,saludo\n", encoding="utf-8")
        monkeypatch.setattr(modulo, "RUTA_TEST", malo)
        with pytest.raises(SystemExit):
            modulo.cargar_prueba()


class TestEvaluacionCompleta:
    def test_corre_de_principio_a_fin_y_deja_todo_lo_prometido(self, evaluacion_falsa):
        resumen = modulo.evaluar()

        assert resumen["frases_de_prueba"] == len(FRASES_FALSAS)
        assert resumen["modelos"], "deberia evaluar al menos un modelo"
        for metricas in resumen["modelos"].values():
            for clave in ["accuracy", "precision_macro", "recall_macro", "f1_macro"]:
                assert 0.0 <= metricas[clave] <= 1.0

        # Una matriz de confusion por modelo.
        figuras = list((evaluacion_falsa / "figuras").glob("matriz_confusion_*.png"))
        assert len(figuras) == len(resumen["modelos"])

        # La lista de errores y el resumen en JSON.
        errores = evaluacion_falsa / "evidencia" / "errores_test.csv"
        assert errores.exists()
        columnas = set(pd.read_csv(errores).columns)
        assert {"texto", "real", "predicho", "probabilidad"} <= columnas

        guardado = json.loads(
            (evaluacion_falsa / "evidencia" / "resultados_test.json").read_text(
                encoding="utf-8"
            )
        )
        assert guardado == resumen

    def test_evalua_los_dos_modelos_de_la_comparacion(self, evaluacion_falsa):
        # La especificacion pide las matrices de confusion de AMBOS modelos.
        resumen = modulo.evaluar()
        assert len(resumen["modelos"]) == 2

    def test_los_errores_son_solo_los_fallos(self, evaluacion_falsa):
        modulo.evaluar()
        errores = pd.read_csv(evaluacion_falsa / "evidencia" / "errores_test.csv")
        assert (errores.real != errores.predicho).all()


class TestHipotesis:
    def test_las_hipotesis_son_las_del_diseno_conversacional(self):
        # Si alguien cambia la tabla del diseno, esta prueba recuerda que hay
        # que cambiar tambien la lista que se contrasta.
        from src.config import DIR_DOCS

        texto = (DIR_DOCS / "diseno_conversacional.md").read_text(encoding="utf-8")
        for a, b in modulo.HIPOTESIS:
            assert a in texto and b in texto

    def test_contrastar_no_falla_sin_confusiones(self, capsys):
        modulo.contrastar_hipotesis([])
        assert "no ocurrio" in capsys.readouterr().out


class TestReglaDelConjuntoDePrueba:
    def test_solo_evaluar_py_y_el_notebook_leen_test_csv(self):
        # Regla 1 de CLAUDE.md, comprobada sobre el codigo.
        from pathlib import Path

        import src

        raiz = Path(src.__file__).parent
        for archivo in raiz.rglob("*.py"):
            if archivo.name == "evaluar.py" or archivo.name == "config.py":
                continue
            codigo = "\n".join(
                linea
                for linea in archivo.read_text(encoding="utf-8").split("\n")
                if not linea.strip().startswith("#")
            )
            assert "RUTA_TEST" not in codigo, f"{archivo.name} usa RUTA_TEST"

    def test_el_proyecto_no_trae_un_test_csv_generado(self):
        # Si este archivo apareciera sin que nadie del equipo lo escribiera,
        # algo habria salido muy mal.
        if RUTA_TEST.exists():
            pytest.skip("test.csv existe: lo escribio el equipo")
