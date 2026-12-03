"""Limpieza y tokenizacion del texto en español.

Dos funciones publicas, que son las mismas que usan el entrenamiento y la
inferencia porque viven dentro del Pipeline serializado:

- `normalizar(texto)`: deja el texto en una forma canonica.
- `tokenizar(texto)`: parte en palabras y quita las vacias.

Por que importa que sean las mismas: si el entrenamiento limpiara el texto de
una forma y el chatbot de otra, el modelo recibiria en produccion vectores con
un vocabulario distinto al que aprendio, y fallaria sin dar ningun error
visible. Al ir dentro del Pipeline, joblib las guarda junto con el modelo.
"""

import re
import unicodedata

from src.nlp.stopwords_es import STOPWORDS_ES

# Todo lo que no sea letra (incluida la ñ), digito o espacio se considera
# puntuacion y se elimina. Al usar \w con la bandera UNICODE, la ñ y las
# vocales acentuadas cuentan como letras, asi que este patron no las toca:
# los acentos ya los quito el paso anterior.
_PUNTUACION = re.compile(r"[^\w\s]", flags=re.UNICODE)
_ESPACIOS = re.compile(r"\s+")


def normalizar(texto: str) -> str:
    """Devuelve el texto en forma canonica.

    Los cuatro pasos, en este orden exacto:

    1. Minusculas. "RAM" y "ram" deben ser el mismo termino.
    2. Quitar acentos. "cuántica" y "cuantica" deben ser el mismo termino,
       porque los usuarios escriben sin acentos la mitad del tiempo.
    3. Quitar puntuacion, incluidos los signos de apertura ¿ y ¡ del español.
    4. Colapsar espacios repetidos y recortar los de las orillas.

    El detalle del paso 2: `unicodedata.normalize("NFD", ...)` descompone cada
    letra acentuada en dos caracteres, la letra base y el acento suelto. El
    acento suelto pertenece a la categoria Unicode "Mn" (Mark, nonspacing), asi
    que se filtra por categoria. La ñ SOBREVIVE porque en NFD se descompone en
    n + tilde combinante... y por eso se recompone despues con NFC: hay que
    conservar la distincion entre "ano" y "año".

    >>> normalizar("¿Qué es la MEMORIA RAM?")
    'que es la memoria ram'
    >>> normalizar("¿Cómo funciona el año de la niña?")
    'como funciona el año de la niña'
    """
    if not texto:
        return ""

    # 1. Minusculas
    texto = texto.lower()

    # 2. Quitar acentos conservando la ñ.
    #    Se descompone, se eliminan las marcas EXCEPTO la tilde de la ñ
    #    (U+0303, COMBINING TILDE), y se recompone.
    descompuesto = unicodedata.normalize("NFD", texto)
    sin_acentos = "".join(
        caracter
        for caracter in descompuesto
        if unicodedata.category(caracter) != "Mn" or caracter == "̃"
    )
    texto = unicodedata.normalize("NFC", sin_acentos)

    # 3. Quitar puntuacion (¿ ¡ ? ! , . ; : " ' - etc.)
    texto = _PUNTUACION.sub(" ", texto)

    # 4. Colapsar espacios
    texto = _ESPACIOS.sub(" ", texto).strip()

    return texto


def tokenizar(texto: str) -> list[str]:
    """Parte el texto en palabras utiles y descarta las vacias.

    Recibe texto que normalmente ya paso por `normalizar()` (el
    TfidfVectorizer llama primero al preprocessor y luego al tokenizer), pero
    normaliza de nuevo por seguridad: asi la funcion es correcta si alguien la
    llama sola, por ejemplo desde una prueba o desde el script de revision del
    dataset.

    No se aplica stemming ni lematizacion. El TF-IDF de n-gramas de caracteres
    (3 a 5) que acompaña al de palabras ya captura las raices compartidas:
    "funciona", "funcionamiento" y "funcionan" comparten casi todos sus
    trigramas. Agregar un stemmer traeria una dependencia mas y haria el
    resultado mas dificil de explicar, sin ganancia clara en un dataset de 400
    frases cortas.

    >>> tokenizar("¿Qué es la memoria RAM?")
    ['que', 'memoria', 'ram']
    >>> tokenizar("¿Para qué sirve?")
    ['para', 'que', 'sirve']
    """
    normalizado = normalizar(texto)
    if not normalizado:
        return []

    return [
        palabra
        for palabra in normalizado.split(" ")
        if palabra and palabra not in STOPWORDS_ES
    ]
