"""Configuracion central del proyecto CompuGuia.

Un unico lugar donde viven las rutas y las constantes numericas. Cualquier
modulo que necesite una ruta o un umbral lo importa de aqui, de modo que no
haya rutas escritas a mano repartidas por el codigo.

Las rutas se calculan a partir de la ubicacion de este archivo, no del
directorio desde donde se ejecuta el programa. Asi `python -m src.modelo.entrenar`
y el notebook en `notebooks/` encuentran los mismos archivos.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------

# config.py vive en <raiz>/src/config.py, por eso dos .parent para llegar a la raiz.
RAIZ = Path(__file__).resolve().parent.parent

DIR_DATOS = RAIZ / "data"
DIR_CONOCIMIENTO = DIR_DATOS / "conocimiento"
DIR_MODELOS = RAIZ / "modelos"
DIR_DOCS = RAIZ / "docs"
DIR_FIGURAS = DIR_DOCS / "figuras"

# Conjuntos de datos
RUTA_TRAIN = DIR_DATOS / "train.csv"

# ADVERTENCIA: RUTA_TEST solo la pueden usar src/modelo/evaluar.py y la ultima
# celda del notebook. Ninguna decision del proyecto (hiperparametros, umbral,
# stopwords, reglas de dialogo) se toma mirando este archivo. Ver regla 1 de
# CLAUDE.md.
RUTA_TEST = DIR_DATOS / "test.csv"

# Base de conocimiento
RUTA_TEMAS = DIR_CONOCIMIENTO / "temas.json"
RUTA_RESPUESTAS = DIR_CONOCIMIENTO / "respuestas.json"
RUTA_COMPARACIONES = DIR_CONOCIMIENTO / "comparaciones.json"
RUTA_GENERALES = DIR_CONOCIMIENTO / "generales.json"

# Modelo entrenado
RUTA_PIPELINE = DIR_MODELOS / "pipeline.joblib"

# Los dos modelos candidatos, cada uno con sus mejores hiperparametros, se
# guardan aparte. El elegido es ademas pipeline.joblib. Tenerlos los dos
# permite que la evaluacion final dibuje las matrices de confusion de ambos
# sin volver a entrenar (seccion 7 de CLAUDE.md).
DIR_COMPARACION = DIR_MODELOS / "comparacion"
RUTA_METADATA = DIR_MODELOS / "metadata.json"

# ---------------------------------------------------------------------------
# Reproducibilidad
# ---------------------------------------------------------------------------

# Semilla unica para todo lo aleatorio: particiones de validacion cruzada,
# barajado de datos y los propios clasificadores. Fijarla hace que dos
# ejecuciones den exactamente el mismo resultado.
RANDOM_STATE = 42

# Numero de particiones de la validacion cruzada estratificada.
N_PARTICIONES_CV = 5

# ---------------------------------------------------------------------------
# Umbrales del gestor de dialogo
# ---------------------------------------------------------------------------

# Umbral de confianza (tau). Si la probabilidad maxima que da el clasificador
# es menor que este valor, el bot no adivina: pide aclaracion o aplica la
# regla de elipsis (R3/R4 de CLAUDE.md).
#
# Este valor es un PROVISIONAL. En la Fase 4 se recalcula con
# cross_val_predict sobre train, eligiendo el tau que maximiza el F1 macro, y
# el valor definitivo queda guardado en modelos/metadata.json. El gestor de
# dialogo debe leerlo de la metadata y usar este solo como respaldo.
UMBRAL_CONFIANZA = 0.40

# Margen de ambiguedad. Si las dos intenciones mas probables estan mas cerca
# que esto (p1 - p2 < margen), el bot pregunta cual de las dos quiere el
# usuario (regla R5 de CLAUDE.md).
MARGEN_AMBIGUEDAD = 0.15

# ---------------------------------------------------------------------------
# Deteccion de temas
# ---------------------------------------------------------------------------

# Umbral de similitud para difflib.get_close_matches al comparar un token con
# los sinonimos de los temas. 0.85 es deliberadamente exigente: tolera erratas
# ("procesadr" -> "procesador") sin confundir palabras distintas.
CUTOFF_COINCIDENCIA = 0.85

# Longitud minima de un token para intentar coincidencia aproximada. Las
# palabras de 3 caracteres o menos se parecen demasiado entre si y producirian
# falsos positivos.
LONGITUD_MINIMA_TOKEN = 4

# ---------------------------------------------------------------------------
# Respuestas
# ---------------------------------------------------------------------------

# Cuantas respuestas recientes se recuerdan por combinacion tema+intencion
# para no repetir la misma variante en turnos seguidos.
MEMORIA_VARIANTES = 2
