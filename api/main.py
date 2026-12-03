"""API HTTP de CompuGuia (FastAPI).

Es un adaptador delgado: no toma ninguna decision de conversacion. Recibe un
mensaje, se lo pasa al gestor de dialogo y devuelve lo que este conteste. Toda
la logica vive en `src/`, que no sabe que esta API existe (regla 5 del
proyecto): se podria borrar esta carpeta entera y el chatbot seguiria
funcionando por consola.

Endpoints:

    POST /chat       {"sesion_id": str, "mensaje": str}  -> respuesta del bot
    POST /reiniciar  {"sesion_id": str}                  -> borra esa sesion
    GET  /salud                                          -> estado del modelo

Para levantarla:

    uvicorn api.main:app --reload

`--reload` reinicia el servidor al guardar un archivo; es comodo mientras se
desarrolla y no debe usarse en produccion.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.dialogo.estado import EstadoConversacion
from src.dialogo.gestor import GestorDialogo

# ---------------------------------------------------------------------------
# Estado del servidor
# ---------------------------------------------------------------------------

# Una sola instancia del gestor para todo el servidor: carga el pipeline una
# vez. El gestor no guarda estado, asi que compartirlo entre sesiones es
# seguro.
_gestor: GestorDialogo | None = None

# Las sesiones viven en un diccionario en memoria.
#
# LIMITACION CONOCIDA Y ACEPTADA: si el servidor se reinicia, todas las
# conversaciones se pierden, y con varios procesos de uvicorn cada uno tendria
# su propio diccionario. Para el alcance de este proyecto (una demostracion en
# una maquina) es suficiente; una version real usaria Redis o una base de
# datos. Queda documentado en el README.
_sesiones: dict[str, EstadoConversacion] = {}

# Cuantas sesiones se guardan como maximo. Sin este limite, un cliente que
# genere un sesion_id nuevo por mensaje haria crecer el diccionario sin fin.
MAXIMO_SESIONES = 500


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    """Carga el modelo al arrancar, no en la primera peticion.

    Asi el primer usuario no paga el segundo largo de cargar el pipeline, y si
    el modelo falta el servidor avisa al arrancar en vez de romperse a mitad
    de una conversacion.
    """
    global _gestor
    _gestor = GestorDialogo()
    yield
    _sesiones.clear()


app = FastAPI(
    title="CompuGuia",
    description=(
        "Chatbot de introduccion a la computacion. El nucleo de IA es un "
        "clasificador de intenciones entrenado por el equipo; no hay LLM."
    ),
    version="1.0",
    lifespan=ciclo_de_vida,
)

# CORS: el frontend se sirve desde otro puerto (5500) que el navegador trata
# como un origen distinto, y sin esto bloquearia las peticiones. Se listan los
# origenes locales en vez de abrir a "*".
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Esquemas de entrada y salida
# ---------------------------------------------------------------------------


class PeticionChat(BaseModel):
    sesion_id: str = Field(min_length=1, max_length=100)
    mensaje: str = Field(min_length=1, max_length=500)


class PeticionSesion(BaseModel):
    sesion_id: str = Field(min_length=1, max_length=100)


class RespuestaChat(BaseModel):
    respuesta: str
    debug: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------


def obtener_gestor() -> GestorDialogo:
    if _gestor is None:
        raise HTTPException(status_code=503, detail="El modelo no esta cargado.")
    return _gestor


def estado_de(sesion_id: str) -> EstadoConversacion:
    """Devuelve el estado de una sesion, creandolo si es la primera vez."""
    if sesion_id not in _sesiones:
        if len(_sesiones) >= MAXIMO_SESIONES:
            # Se descarta la sesion mas antigua. Los diccionarios de Python
            # conservan el orden de insercion, asi que la primera clave es la
            # que lleva mas tiempo sin crearse.
            _sesiones.pop(next(iter(_sesiones)))
        _sesiones[sesion_id] = EstadoConversacion()
    return _sesiones[sesion_id]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.post("/chat", response_model=RespuestaChat)
def chat(peticion: PeticionChat, debug: bool = False) -> RespuestaChat:
    """Responde a un mensaje dentro de una conversacion.

    Con `?debug=true` devuelve tambien la intencion, las probabilidades, los
    temas detectados y la regla aplicada. El frontend lo usa en su casilla
    "mostrar debug" y es lo que se ensena en la presentacion.
    """
    gestor = obtener_gestor()
    estado = estado_de(peticion.sesion_id)
    respuesta = gestor.responder(peticion.mensaje, estado)
    return RespuestaChat(
        respuesta=respuesta.texto,
        debug=respuesta.debug if debug else None,
    )


@app.post("/reiniciar")
def reiniciar(peticion: PeticionSesion) -> dict[str, Any]:
    """Borra el contexto de una sesion.

    Es el equivalente por HTTP de la regla R1. Responde lo mismo exista o no
    la sesion: pedir olvidar algo que ya no esta no es un error.
    """
    estado = _sesiones.get(peticion.sesion_id)
    if estado is not None:
        estado.reiniciar()
    return {"ok": True, "sesion_id": peticion.sesion_id}


@app.get("/salud")
def salud() -> dict[str, Any]:
    """Dice si el modelo esta cargado y cual es."""
    if _gestor is None:
        return {"modelo_cargado": False}
    return {
        "modelo_cargado": True,
        "modelo": _gestor.clasificador.nombre_modelo,
        "umbral_confianza": _gestor.clasificador.umbral,
        "margen_ambiguedad": _gestor.clasificador.margen_ambiguedad,
        "intenciones": len(_gestor.clasificador.clases),
        "sesiones_activas": len(_sesiones),
    }
