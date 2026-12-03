"""Lista propia de palabras vacias (stopwords) del español.

Se escribe a mano a proposito. NLTK y spaCy traen listas mejores, pero
descargan recursos por internet al instalarse, lo que rompe la
reproducibilidad del proyecto: quien clone el repositorio sin conexion no
podria ejecutarlo. Una lista propia es auditable, cabe en una pantalla y no
depende de nada externo.

REGLA CRITICA
-------------
Las palabras que distinguen intenciones NO son stopwords, aunque en una lista
generica del español si lo serian. El clasificador decide "que quiere saber el
usuario", y esa informacion vive justamente en:

- Interrogativas: que, como, cuando, quien, cual, cuales, donde, cuanto
- Preposiciones de finalidad: por, para   ("¿PARA QUE sirve?" -> utilidad)
- Sustantivos de intencion: diferencia, tipos, ejemplo, clases, origen, historia

Quitar "para" y "por" borraria la frontera entre `definicion` ("¿que es la
GPU?") y `utilidad` ("¿para que sirve la GPU?"), que son las dos clases que mas
se confunden. Ver docs/diseno_conversacional.md, seccion 7.

Las palabras estan escritas YA NORMALIZADAS: minusculas y sin acentos, porque
`tokenizar()` las compara contra texto que ya paso por `normalizar()`.
"""

# ---------------------------------------------------------------------------
# Palabras vacias
# ---------------------------------------------------------------------------

STOPWORDS_ES: frozenset[str] = frozenset(
    {
        # Articulos
        "el", "la", "los", "las", "un", "una", "unos", "unas", "lo",
        # Preposiciones que no aportan intencion
        # (por y para quedan DELIBERADAMENTE fuera)
        "a", "al", "de", "del", "en", "con", "sin", "sobre", "entre",
        "hasta", "desde", "hacia", "tras", "durante", "mediante", "segun",
        "ante", "bajo", "contra",
        # Conjunciones
        "y", "e", "o", "u", "ni", "pero", "aunque", "sino", "porque",
        # Verbo ser y estar (formas mas comunes)
        # ("eres" queda fuera: es la senal mas fuerte de sobre_el_bot,
        #  como en "¿eres ChatGPT?" o "¿eres una IA?")
        "es", "son", "era", "eran", "ser", "sea", "fue", "fueron", "soy",
        "somos", "esta", "estan", "estoy", "estar", "estaba",
        # Verbo haber (auxiliar)
        "ha", "han", "he", "hemos", "haber", "habia", "hay",
        # Demostrativos y posesivos
        "este", "esta", "estos", "estas", "ese", "esa", "esos", "esas",
        "esto", "eso", "aquel", "aquella", "aquello",
        "mi", "mis", "tu", "tus", "su", "sus", "nuestro", "nuestra",
        # Pronombres
        "me", "te", "se", "nos", "le", "les", "yo", "ti",
        # Adverbios de grado y relleno
        "muy", "tan", "mas", "menos", "ya", "tambien", "solo", "solamente",
        "bien", "asi", "ahi", "aqui", "alla", "entonces", "pues", "ok",
        "bueno", "oye", "mira", "digo", "osea", "este",
        # Cortesia
        "porfavor", "porfa", "favor", "gracia",
    }
)


def es_stopword(palabra: str) -> bool:
    """Indica si una palabra ya normalizada es una palabra vacia."""
    return palabra in STOPWORDS_ES


# ---------------------------------------------------------------------------
# Palabras protegidas
# ---------------------------------------------------------------------------

# Estas palabras NUNCA deben entrar en STOPWORDS_ES. La prueba
# tests/test_preprocesamiento.py verifica que la interseccion este vacia, para
# que nadie las agregue por descuido en una sesion futura.
PALABRAS_PROTEGIDAS: frozenset[str] = frozenset(
    {
        # Interrogativas
        "que", "como", "cuando", "quien", "quienes", "cual", "cuales",
        "donde", "cuanto", "cuanta", "cuantos", "cuantas",
        # Finalidad: separan definicion de utilidad
        "por", "para",
        # Sustantivos y verbos de intencion
        "diferencia", "diferencias", "diferencian", "distingue", "distinguen",
        "tipos", "tipo", "clases", "clase", "categorias", "variedades",
        "ejemplo", "ejemplos", "menciona", "nombrame", "dame", "dime",
        "sirve", "sirven", "serviria", "ventajas", "beneficios", "utilidad",
        "importante", "importancia", "importa",
        "origen", "historia", "invento", "creo", "nacio", "surgio",
        "curioso", "curiosa", "curiosidad", "interesante", "sorprendente",
        "nuevo", "futuro", "actual", "actualmente", "avanzado", "tendencia",
        "funciona", "funcionan", "funcionamiento", "funcionas", "trabaja",
        "significa", "definicion", "defineme", "consiste", "refiere",
        "mismo", "mejor", "compara", "comparalos",
        "no",  # la negacion cambia el sentido: "no son lo mismo"
        "algo",  # senal fuerte de dato_curioso y ejemplos
        "sabes", "puedes", "ayuda", "ayudas",
        "eres", "hizo", "programo",  # senales de sobre_el_bot
        "reinicia", "olvida", "borra", "empecemos", "cero", "resetea",
    }
)
