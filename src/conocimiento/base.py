"""Carga y consulta la base de conocimiento.

La base de conocimiento son cuatro archivos JSON, no codigo:

- `temas.json`: los 22 temas con sus sinonimos y su bloque.
- `respuestas.json`: tema -> intencion -> 3 variantes de respuesta.
- `comparaciones.json`: par de temas -> 3 variantes.
- `generales.json`: respuestas que no dependen de ningun tema.

Que esten en JSON y no en Python es deliberado: agregar un tema o corregir una
respuesta no deberia requerir tocar codigo ni reentrenar nada. El clasificador
aprende a reconocer INTENCIONES; el contenido de las respuestas es un dato
editable.

Esta clase es la unica puerta de entrada a esos archivos. El gestor de dialogo
le pregunta a ella y nunca abre un JSON por su cuenta.
"""

import json
import random
from dataclasses import dataclass, field

from src.config import (
    MEMORIA_VARIANTES,
    RANDOM_STATE,
    RUTA_COMPARACIONES,
    RUTA_GENERALES,
    RUTA_RESPUESTAS,
    RUTA_TEMAS,
)

# Las 9 intenciones que piden contenido sobre un tema. Las otras 7
# (saludo, despedida, agradecimiento, capacidades, sobre_el_bot, reiniciar,
# fuera_dominio) se responden desde generales.json y no necesitan tema.
INTENCIONES_DE_CONTENIDO = (
    "definicion",
    "funcionamiento",
    "tipos",
    "ejemplos",
    "diferencias",
    "historia",
    "utilidad",
    "dato_curioso",
    "actualidad",
)

# Como se nombra cada intencion al sugerirla en una respuesta de aclaracion.
# "Puedo darte su definicion, como funciona o para que sirve".
NOMBRE_INTENCION = {
    "definicion": "su definición",
    "funcionamiento": "cómo funciona",
    "tipos": "qué tipos hay",
    "ejemplos": "algunos ejemplos",
    "diferencias": "una comparación",
    "historia": "su historia",
    "utilidad": "para qué sirve",
    "dato_curioso": "un dato curioso",
    "actualidad": "su estado actual",
}


@dataclass
class RegistroDeUso:
    """Recuerda qué variantes se usaron, para no repetirlas enseguida.

    La especificacion pide 3 variantes por respuesta. Si el bot eligiera al
    azar cada vez, repetiria la misma con probabilidad de un tercio y la
    conversacion se sentiria robotica. Esta clase recuerda las ultimas
    `MEMORIA_VARIANTES` usadas por clave y las evita mientras queden otras.
    """

    usadas: dict[str, list[int]] = field(default_factory=dict)

    def elegir(self, clave: str, total: int, azar: random.Random) -> int:
        recientes = self.usadas.get(clave, [])
        disponibles = [i for i in range(total) if i not in recientes]
        if not disponibles:
            # Ya se usaron todas: se reinicia el registro de esta clave.
            disponibles = list(range(total))
            recientes = []
        elegido = azar.choice(disponibles)
        recientes.append(elegido)
        self.usadas[clave] = recientes[-MEMORIA_VARIANTES:]
        return elegido

    def limpiar(self) -> None:
        self.usadas.clear()


class BaseConocimiento:
    """Lee los JSON una vez y responde consultas sobre su contenido."""

    def __init__(
        self,
        ruta_temas=RUTA_TEMAS,
        ruta_respuestas=RUTA_RESPUESTAS,
        ruta_comparaciones=RUTA_COMPARACIONES,
        ruta_generales=RUTA_GENERALES,
        semilla: int = RANDOM_STATE,
    ):
        self.temas = self._cargar(ruta_temas)
        self.respuestas = self._cargar(ruta_respuestas)
        self.comparaciones = self._cargar(ruta_comparaciones)
        self.generales = self._cargar(ruta_generales)
        # Generador propio con semilla fija: la eleccion de variante es
        # reproducible, que es lo que permite escribir pruebas sobre ella.
        self.azar = random.Random(semilla)

    @staticmethod
    def _cargar(ruta) -> dict:
        with open(ruta, encoding="utf-8") as archivo:
            return json.load(archivo)

    # ------------------------------------------------------------------
    # Consultas sobre temas
    # ------------------------------------------------------------------

    def existe_tema(self, id_tema: str) -> bool:
        return id_tema in self.temas

    def nombre_tema(self, id_tema: str) -> str:
        """Nombre legible del tema, para usarlo dentro de una frase."""
        return self.temas.get(id_tema, {}).get("nombre", id_tema)

    def bloque_de(self, id_tema: str) -> str:
        return self.temas.get(id_tema, {}).get("bloque", "")

    def temas_por_bloque(self) -> dict[str, list[str]]:
        agrupados: dict[str, list[str]] = {}
        for id_tema, datos in self.temas.items():
            agrupados.setdefault(datos["bloque"], []).append(id_tema)
        return agrupados

    # ------------------------------------------------------------------
    # Consultas sobre respuestas de tema + intencion
    # ------------------------------------------------------------------

    def tiene(self, id_tema: str, intencion: str) -> bool:
        """Indica si existe contenido para esa combinacion.

        Es la pregunta que necesita la regla R8 del gestor: si la combinacion
        no existe, hay que responder `sin_contenido` y sugerir alternativas en
        lugar de inventar.
        """
        return bool(self.respuestas.get(id_tema, {}).get(intencion))

    def intenciones_de(self, id_tema: str) -> list[str]:
        """Intenciones con contenido para ese tema, en orden didactico.

        El orden sigue `INTENCIONES_DE_CONTENIDO` y no el del archivo JSON,
        para que las sugerencias siempre empiecen por la definicion y suenen
        iguales en toda la conversacion.
        """
        disponibles = self.respuestas.get(id_tema, {})
        return [i for i in INTENCIONES_DE_CONTENIDO if disponibles.get(i)]

    def responder(
        self, id_tema: str, intencion: str, registro: RegistroDeUso | None = None
    ) -> str | None:
        """Devuelve una variante de la respuesta, o None si no existe."""
        variantes = self.respuestas.get(id_tema, {}).get(intencion)
        if not variantes:
            return None
        if registro is None:
            return self.azar.choice(variantes)
        indice = registro.elegir(f"{id_tema}|{intencion}", len(variantes), self.azar)
        return variantes[indice]

    # ------------------------------------------------------------------
    # Comparaciones
    # ------------------------------------------------------------------

    @staticmethod
    def clave_par(tema_a: str, tema_b: str) -> str:
        """Construye la clave de una comparacion.

        Los dos ids se ordenan alfabeticamente y se unen con "|". Ordenarlos
        es lo que permite guardar cada par una sola vez: "ram y disco" y
        "disco y ram" generan la misma clave.
        """
        return "|".join(sorted([tema_a, tema_b]))

    def tiene_comparacion(self, tema_a: str, tema_b: str) -> bool:
        return bool(self.comparaciones.get(self.clave_par(tema_a, tema_b)))

    def comparar(
        self, tema_a: str, tema_b: str, registro: RegistroDeUso | None = None
    ) -> str | None:
        clave = self.clave_par(tema_a, tema_b)
        variantes = self.comparaciones.get(clave)
        if not variantes:
            return None
        if registro is None:
            return self.azar.choice(variantes)
        indice = registro.elegir(f"comp|{clave}", len(variantes), self.azar)
        return variantes[indice]

    def comparaciones_de(self, id_tema: str) -> list[str]:
        """Temas con los que ese tema se puede comparar.

        Sirve para sugerir alternativas cuando el par pedido no existe:
        "no tengo esa comparacion, pero la RAM si la puedo comparar con...".
        """
        companeros = []
        for clave in self.comparaciones:
            a, b = clave.split("|")
            if a == id_tema:
                companeros.append(b)
            elif b == id_tema:
                companeros.append(a)
        return sorted(companeros)

    def pares_disponibles(self) -> list[tuple[str, str]]:
        return [tuple(c.split("|")) for c in self.comparaciones]

    # ------------------------------------------------------------------
    # Respuestas generales
    # ------------------------------------------------------------------

    def general(
        self, clave: str, registro: RegistroDeUso | None = None, **plantilla
    ) -> str:
        """Devuelve una respuesta general, rellenando sus plantillas.

        Las variantes pueden traer marcas como {tema} o {sugerencias}. Se
        rellenan con los valores que se pasen por nombre. Si una variante usa
        una marca para la que no se dio valor, se prueban las demas variantes
        antes de fallar: asi se pueden mezclar variantes con y sin plantilla
        bajo la misma clave.
        """
        variantes = self.generales.get(clave)
        if not variantes:
            raise KeyError(
                f"La clave '{clave}' no existe en generales.json. "
                f"Claves disponibles: {sorted(self.generales)}"
            )

        orden = list(range(len(variantes)))
        if registro is not None:
            primera = registro.elegir(f"gen|{clave}", len(variantes), self.azar)
            orden = [primera] + [i for i in orden if i != primera]
        else:
            self.azar.shuffle(orden)

        for indice in orden:
            try:
                return variantes[indice].format(**plantilla)
            except KeyError:
                continue  # esa variante pide un valor que no se dio
        raise KeyError(
            f"Ninguna variante de '{clave}' se puede rellenar con "
            f"{sorted(plantilla)}"
        )

    # ------------------------------------------------------------------
    # Texto de apoyo para las aclaraciones
    # ------------------------------------------------------------------

    def sugerencias_de(self, id_tema: str, maximo: int = 3) -> str:
        """Frase con las intenciones disponibles para un tema.

        Devuelve algo como "su definición, cómo funciona o para qué sirve",
        lista para insertarse en {sugerencias}.
        """
        nombres = [
            NOMBRE_INTENCION[i] for i in self.intenciones_de(id_tema)[:maximo]
        ]
        return self.enumerar(nombres)

    @staticmethod
    def enumerar(elementos: list[str]) -> str:
        """Une una lista en una enumeracion en español: "a, b o c"."""
        if not elementos:
            return ""
        if len(elementos) == 1:
            return elementos[0]
        return ", ".join(elementos[:-1]) + " o " + elementos[-1]

    def nombre_de_intencion(self, intencion: str) -> str:
        return NOMBRE_INTENCION.get(intencion, intencion)
