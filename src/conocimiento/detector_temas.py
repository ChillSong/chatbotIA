"""Detecta de que tema habla un mensaje.

El clasificador entrenado decide QUE quiere saber el usuario (la intencion).
Este modulo decide DE QUE habla (el tema). Son dos problemas distintos y se
resuelven con herramientas distintas, a proposito:

- La intencion se aprende, porque hay infinitas formas de pedir una definicion.
- El tema se busca en un diccionario, porque la lista de temas es cerrada y
  conocida. Entrenar un clasificador de temas con 22 clases y 400 frases daria
  peor resultado que una busqueda por sinonimos, y seria imposible de corregir:
  para agregar un tema habria que reentrenar, en vez de editar un JSON.

Dos mecanismos, en este orden:

1. Coincidencia exacta de sinonimo sobre el texto normalizado. Se buscan
   primero los sinonimos de varias palabras ("tarjeta grafica") antes que los
   de una sola ("grafica"), para que gane siempre la coincidencia mas larga.
2. Coincidencia aproximada con `difflib.get_close_matches`, solo para tokens de
   4 caracteres o mas y con un cutoff exigente de 0.85. Esto tolera erratas
   reales ("procesadr" -> "procesador") sin confundir palabras cortas distintas
   entre si.
"""

import difflib
import json
from dataclasses import dataclass

from src.config import (
    CUTOFF_COINCIDENCIA,
    LONGITUD_MINIMA_TOKEN,
    RUTA_TEMAS,
)
from src.nlp.preprocesamiento import normalizar, tokenizar


@dataclass(frozen=True)
class TemaDetectado:
    """Un tema encontrado en el mensaje.

    `posicion` es donde aparecio en el texto normalizado. Sirve para saber el
    orden en que el usuario menciono los temas, que importa en las
    comparaciones: en "la diferencia entre la RAM y el disco", el primero es
    la RAM.
    """

    id_tema: str
    nombre: str
    bloque: str
    coincidencia: str
    exacta: bool
    posicion: int


class DetectorTemas:
    """Busca temas del dominio dentro de un mensaje."""

    def __init__(self, ruta_temas=RUTA_TEMAS):
        with open(ruta_temas, encoding="utf-8") as archivo:
            self.temas: dict = json.load(archivo)

        # Indice sinonimo -> id de tema. Los sinonimos del JSON ya estan sin
        # acentos, pero se normalizan igual para no depender de eso.
        self.indice: dict[str, str] = {}
        for id_tema, datos in self.temas.items():
            for sinonimo in datos["sinonimos"]:
                self.indice[normalizar(sinonimo)] = id_tema

        # Sinonimos ordenados de mas largo a mas corto. Asi "tarjeta grafica"
        # se prueba antes que "grafica" y no se pierde la coincidencia buena.
        self.sinonimos_por_longitud: list[str] = sorted(
            self.indice, key=len, reverse=True
        )

        # Solo los sinonimos de una palabra sirven para coincidencia
        # aproximada: comparar un token contra una frase de dos palabras nunca
        # pasaria el cutoff.
        self.sinonimos_simples: list[str] = [
            s for s in self.indice if " " not in s and len(s) >= LONGITUD_MINIMA_TOKEN
        ]

    def detectar(self, mensaje: str) -> list[TemaDetectado]:
        """Devuelve los temas del mensaje, en el orden en que aparecen.

        Nunca repite un tema: si el usuario dice "la RAM y la memoria ram",
        es un solo tema.
        """
        texto = normalizar(mensaje)
        if not texto:
            return []

        encontrados: dict[str, TemaDetectado] = {}
        # Mapa de posiciones ya consumidas, para que un sinonimo largo que ya
        # coincidio impida que uno corto contenido en el vuelva a coincidir.
        consumido = [False] * len(texto)

        # --- Paso 1: coincidencia exacta, de mas largo a mas corto ---
        for sinonimo in self.sinonimos_por_longitud:
            inicio = 0
            while True:
                pos = texto.find(sinonimo, inicio)
                if pos == -1:
                    break
                inicio = pos + 1

                # Debe ser palabra completa, no un trozo dentro de otra:
                # "so" no debe coincidir dentro de "software".
                antes_ok = pos == 0 or texto[pos - 1] == " "
                fin = pos + len(sinonimo)
                despues_ok = fin == len(texto) or texto[fin] == " "
                if not (antes_ok and despues_ok):
                    continue

                if any(consumido[pos:fin]):
                    continue

                id_tema = self.indice[sinonimo]
                for i in range(pos, fin):
                    consumido[i] = True

                if id_tema not in encontrados:
                    datos = self.temas[id_tema]
                    encontrados[id_tema] = TemaDetectado(
                        id_tema=id_tema,
                        nombre=datos["nombre"],
                        bloque=datos["bloque"],
                        coincidencia=sinonimo,
                        exacta=True,
                        posicion=pos,
                    )

        # --- Paso 2: coincidencia aproximada sobre los tokens sobrantes ---
        if not encontrados:
            for token in tokenizar(texto):
                if len(token) < LONGITUD_MINIMA_TOKEN:
                    continue
                parecidos = difflib.get_close_matches(
                    token, self.sinonimos_simples, n=1, cutoff=CUTOFF_COINCIDENCIA
                )
                if not parecidos:
                    continue
                id_tema = self.indice[parecidos[0]]
                if id_tema in encontrados:
                    continue
                datos = self.temas[id_tema]
                encontrados[id_tema] = TemaDetectado(
                    id_tema=id_tema,
                    nombre=datos["nombre"],
                    bloque=datos["bloque"],
                    coincidencia=parecidos[0],
                    exacta=False,
                    posicion=texto.find(token),
                )

        return sorted(encontrados.values(), key=lambda t: t.posicion)

    def ids(self, mensaje: str) -> list[str]:
        """Atajo: solo los identificadores de los temas detectados."""
        return [t.id_tema for t in self.detectar(mensaje)]

    def existe(self, id_tema: str) -> bool:
        return id_tema in self.temas

    def nombre_de(self, id_tema: str) -> str:
        return self.temas[id_tema]["nombre"]
