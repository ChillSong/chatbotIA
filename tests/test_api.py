"""Pruebas de la API HTTP (Fase 6).

Usan `TestClient` de FastAPI, que llama a la aplicacion en el mismo proceso:
no hace falta levantar uvicorn ni abrir un puerto. El `with` es obligatorio,
porque es lo que dispara el ciclo de vida que carga el modelo.

Lo que se prueba aqui es el adaptador, no el bot: que las sesiones esten
separadas, que el contrato de entrada y salida sea el de la especificacion y
que los errores se manejen. La conversacion ya se prueba en
`tests/test_conversaciones.py`.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.config import RUTA_PIPELINE

pytestmark = pytest.mark.skipif(
    not RUTA_PIPELINE.exists(),
    reason="Falta modelos/pipeline.joblib: ejecuta `python -m src.modelo.entrenar`",
)


@pytest.fixture(scope="module")
def cliente():
    from api.main import app

    with TestClient(app) as cliente:
        yield cliente


class TestSalud:
    def test_dice_que_el_modelo_esta_cargado(self, cliente):
        datos = cliente.get("/salud").json()
        assert datos["modelo_cargado"] is True
        assert datos["intenciones"] == 16
        assert 0 < datos["umbral_confianza"] < 1


class TestChat:
    def test_responde_a_un_mensaje(self, cliente):
        respuesta = cliente.post(
            "/chat", json={"sesion_id": "prueba-1", "mensaje": "¿qué es la memoria RAM?"}
        )
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert len(datos["respuesta"]) > 20
        # Sin ?debug=true el campo viaja vacio: el usuario final no lo necesita.
        assert datos["debug"] is None

    def test_con_debug_devuelve_como_decidio(self, cliente):
        datos = cliente.post(
            "/chat?debug=true",
            json={"sesion_id": "prueba-2", "mensaje": "¿qué es la memoria RAM?"},
        ).json()
        assert datos["debug"]["regla"]
        assert datos["debug"]["intencion"] == "definicion"
        assert datos["debug"]["temas_detectados"] == ["ram"]

    def test_el_debug_es_json_valido_y_no_trae_tipos_de_numpy(self, cliente):
        # El clasificador devuelve numpy.str_; si se colara, el JSON de la API
        # llevaria "np.str_('definicion')" en vez del texto.
        datos = cliente.post(
            "/chat?debug=true",
            json={"sesion_id": "prueba-3", "mensaje": "¿qué es la memoria RAM?"},
        ).json()
        assert "np.str_" not in str(datos)
        assert isinstance(datos["debug"]["intencion"], str)

    def test_la_conversacion_mantiene_el_contexto(self, cliente):
        cliente.post(
            "/chat", json={"sesion_id": "hilo", "mensaje": "¿qué es la memoria RAM?"}
        )
        datos = cliente.post(
            "/chat?debug=true",
            json={"sesion_id": "hilo", "mensaje": "¿y cómo trabaja por dentro?"},
        ).json()
        assert datos["debug"]["tema_aplicado"] == "ram"

    def test_dos_sesiones_no_se_mezclan(self, cliente):
        # Es la propiedad que hace utilizable la API con varias personas a la vez.
        cliente.post("/chat", json={"sesion_id": "ana", "mensaje": "¿qué es la memoria RAM?"})
        cliente.post("/chat", json={"sesion_id": "luis", "mensaje": "¿qué es el procesador?"})
        datos = cliente.post(
            "/chat?debug=true", json={"sesion_id": "ana", "mensaje": "¿y cómo trabaja por dentro?"}
        ).json()
        assert datos["debug"]["tema_aplicado"] == "ram"

    @pytest.mark.parametrize(
        "cuerpo",
        [
            {"sesion_id": "x"},                      # falta el mensaje
            {"mensaje": "hola"},                     # falta la sesion
            {"sesion_id": "x", "mensaje": ""},       # mensaje vacio
            {"sesion_id": "", "mensaje": "hola"},    # sesion vacia
            {"sesion_id": "x", "mensaje": "a" * 501},  # mensaje demasiado largo
        ],
    )
    def test_rechaza_peticiones_mal_formadas(self, cliente, cuerpo):
        assert cliente.post("/chat", json=cuerpo).status_code == 422


class TestReiniciar:
    def test_borra_el_contexto_de_esa_sesion(self, cliente):
        cliente.post(
            "/chat", json={"sesion_id": "reinicio", "mensaje": "¿qué es la memoria RAM?"}
        )
        assert cliente.post("/reiniciar", json={"sesion_id": "reinicio"}).json()["ok"]

        datos = cliente.post(
            "/chat?debug=true",
            json={"sesion_id": "reinicio", "mensaje": "¿y cómo trabaja por dentro?"},
        ).json()
        # Sin contexto, el bot tiene que pedir el tema.
        assert datos["debug"]["tema_aplicado"] is None

    def test_reiniciar_una_sesion_inexistente_no_es_un_error(self, cliente):
        # Pedir olvidar algo que ya no esta no deberia fallar.
        assert cliente.post("/reiniciar", json={"sesion_id": "no-existe"}).status_code == 200

    def test_no_toca_las_otras_sesiones(self, cliente):
        cliente.post("/chat", json={"sesion_id": "a", "mensaje": "¿qué es la memoria RAM?"})
        cliente.post("/chat", json={"sesion_id": "b", "mensaje": "¿qué es el procesador?"})
        cliente.post("/reiniciar", json={"sesion_id": "a"})
        datos = cliente.post(
            "/chat?debug=true", json={"sesion_id": "b", "mensaje": "¿y cómo trabaja por dentro?"}
        ).json()
        assert datos["debug"]["tema_aplicado"] == "cpu"


class TestLimites:
    def test_el_numero_de_sesiones_no_crece_sin_fin(self, cliente):
        # Un cliente que invente un sesion_id por mensaje llenaria la memoria
        # del servidor. Se descarta la sesion mas antigua.
        from api.main import MAXIMO_SESIONES, _sesiones

        _sesiones.clear()
        for numero in range(MAXIMO_SESIONES + 10):
            cliente.post("/chat", json={"sesion_id": f"s{numero}", "mensaje": "hola"})
        assert len(_sesiones) <= MAXIMO_SESIONES


class TestSeparacionDeCapas:
    def test_el_nucleo_no_importa_la_api(self):
        # Regla 5 del proyecto: src/ no sabe que api/, frontend/ ni cli.py
        # existen. Si alguien lo rompe, esta prueba lo dice.
        from pathlib import Path

        import src

        raiz = Path(src.__file__).parent
        for archivo in raiz.rglob("*.py"):
            texto = archivo.read_text(encoding="utf-8")
            for prohibido in ("import api", "from api", "import cli", "from cli"):
                assert prohibido not in texto, f"{archivo.name} importa {prohibido}"
