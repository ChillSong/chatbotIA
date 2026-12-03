"""Carga del pipeline entrenado y clasificacion de un mensaje del usuario.

Este es el unico modulo que el gestor de dialogo usa para preguntar "que
quiere el usuario". Encapsula tres cosas:

- cargar `modelos/pipeline.joblib` una sola vez (es caro: hay que leer el
  vocabulario completo del vectorizador),
- leer el umbral tau y el margen de ambiguedad de `modelos/metadata.json`, con
  los valores de `config.py` como respaldo,
- devolver, para cada mensaje, las dos intenciones mas probables con sus
  probabilidades y las banderas de baja confianza y de ambiguedad.

El gestor no vuelve a calcular nada de esto: solo lee las banderas.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import joblib

from src.config import (
    MARGEN_AMBIGUEDAD,
    RUTA_METADATA,
    RUTA_PIPELINE,
    UMBRAL_CONFIANZA,
)


@dataclass(frozen=True)
class Prediccion:
    """Lo que el clasificador sabe de un mensaje.

    - `intencion` / `probabilidad`: la clase mas probable y su probabilidad.
    - `segunda` / `probabilidad_segunda`: la siguiente, necesaria para detectar
      ambiguedad (regla R5).
    - `baja_confianza`: probabilidad maxima por debajo de tau (reglas R3 y R4).
    - `ambigua`: las dos primeras estan demasiado cerca (regla R5).
    - `probabilidades`: el vector completo, para el modo depuracion.
    """

    intencion: str
    probabilidad: float
    segunda: str
    probabilidad_segunda: float
    baja_confianza: bool
    ambigua: bool
    probabilidades: dict[str, float]

    @property
    def margen(self) -> float:
        """Distancia entre la primera y la segunda intencion."""
        return self.probabilidad - self.probabilidad_segunda


class Clasificador:
    """Envoltorio del pipeline entrenado."""

    def __init__(
        self,
        ruta_pipeline: Path = RUTA_PIPELINE,
        ruta_metadata: Path = RUTA_METADATA,
    ) -> None:
        if not ruta_pipeline.exists():
            raise FileNotFoundError(
                f"No existe {ruta_pipeline}. Entrena primero con "
                "`python -m src.modelo.entrenar`."
            )
        self.pipeline = joblib.load(ruta_pipeline)
        # Se convierten a str de Python: scikit-learn devuelve numpy.str_, que
        # se arrastra hasta el JSON de la API y hasta el estado del dialogo,
        # donde aparece como "np.str_('definicion')" en vez del texto limpio.
        self.clases: list[str] = [str(clase) for clase in self.pipeline.classes_]

        # El umbral definitivo vive en la metadata, porque lo calculo el
        # entrenamiento. Los valores de config.py son solo el respaldo para el
        # caso de que la metadata falte.
        self.metadata: dict = {}
        if ruta_metadata.exists():
            self.metadata = json.loads(ruta_metadata.read_text(encoding="utf-8"))
        self.umbral = float(self.metadata.get("umbral_confianza", UMBRAL_CONFIANZA))
        self.margen_ambiguedad = float(
            self.metadata.get("margen_ambiguedad", MARGEN_AMBIGUEDAD)
        )

    @property
    def nombre_modelo(self) -> str:
        return str(self.metadata.get("modelo_elegido", "desconocido"))

    def clasificar(self, mensaje: str) -> Prediccion:
        """Clasifica un mensaje y devuelve las dos intenciones mas probables."""
        # El pipeline normaliza y tokeniza por dentro: aqui se le pasa el texto
        # tal como lo escribio el usuario. Asi la transformacion es
        # exactamente la misma que en el entrenamiento.
        vector = self.pipeline.predict_proba([mensaje])[0]
        por_probabilidad = sorted(
            zip(self.clases, vector), key=lambda par: par[1], reverse=True
        )
        (primera, p1), (segunda, p2) = por_probabilidad[0], por_probabilidad[1]

        return Prediccion(
            intencion=primera,
            probabilidad=float(p1),
            segunda=segunda,
            probabilidad_segunda=float(p2),
            baja_confianza=bool(p1 < self.umbral),
            ambigua=bool((p1 - p2) < self.margen_ambiguedad),
            probabilidades={clase: float(valor) for clase, valor in por_probabilidad},
        )


_clasificador: Clasificador | None = None


def obtener_clasificador() -> Clasificador:
    """Devuelve el clasificador compartido, cargandolo la primera vez.

    La API y la consola llaman a esta funcion en vez de construir un
    `Clasificador` propio: cargar el pipeline en cada mensaje seria lento.
    """
    global _clasificador
    if _clasificador is None:
        _clasificador = Clasificador()
    return _clasificador
