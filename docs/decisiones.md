# Decisiones del proyecto, fase por fase

Este archivo es la memoria tecnica del proyecto. Cada fase deja aqui que se
hizo, que se decidio, por que, y que alternativas se descartaron. Es material
directo para el reporte final.

---

## Fase 0 — Estructura y entorno

**Fecha:** 2 de diciembre de 2026

### Que se construyo

| Archivo o carpeta | Para que sirve |
|---|---|
| Arbol de carpetas completo | `data/`, `src/{nlp,conocimiento,modelo,dialogo}/`, `modelos/`, `api/`, `frontend/`, `scripts/`, `notebooks/`, `docs/`, `tests/` |
| `requirements.txt` | Las 15 dependencias con version exacta (`==`) |
| `.gitignore` | Deja fuera el entorno virtual, los archivos compilados de Python y los dos documentos guia |
| `src/config.py` | Rutas, semilla y umbrales en un solo lugar |
| `README.md` | Instalacion y ejecucion paso a paso |
| `src/*/__init__.py` | Convierte cada carpeta de `src/` en un paquete importable |

### Decision 1 — Python 3.11

**Sencillo:** se eligio la version de Python que todas las bibliotecas del
proyecto soportan sin problemas, y que ya estaba instalada en la maquina de
desarrollo.

**Tecnico:** el `python3` del sistema en macOS es 3.9.6, demasiado viejo para
las versiones actuales de scikit-learn y pandas. Se uso Python 3.11.15
(instalado con Homebrew). 3.11 tiene wheels precompiladas para scikit-learn,
scipy, numpy y pandas en todas las plataformas, asi que `pip install` no tiene
que compilar nada: la instalacion es rapida y no depende de tener un compilador
de C.

**Alternativas descartadas:**
- *Python 3.9* (el del sistema): incompatible con las versiones fijadas.
- *Python 3.13*: mas nuevo, pero en el momento de arrancar algunas wheels
  cientificas todavia van con retraso. El riesgo de que un integrante no pueda
  instalar el proyecto no vale la pena.

### Decision 2 — Versiones fijas con `==`

**Sencillo:** se escribio la version exacta de cada biblioteca, no "la mas
nueva". Asi todos los integrantes y el profesor instalan exactamente lo mismo.

**Tecnico:** el pipeline se guarda con `joblib`, que serializa objetos de
Python. Cargar un pipeline de scikit-learn con una version distinta de la que lo
creo produce `InconsistentVersionWarning` y, en cambios mayores, puede fallar.
Fijar `scikit-learn==1.9.1` elimina ese riesgo. Las versiones no se inventaron:
se instalaron primero sin restriccion y se capturo el resultado con `pip list`.

**Alternativa descartada:** rangos tipo `>=1.9,<2.0`. Mas comodos para
mantener, pero rompen la reproducibilidad, que es un criterio explicito de
evaluacion.

### Decision 3 — `modelos/pipeline.joblib` se versiona en Git

**Sencillo:** el modelo entrenado se guarda en el repositorio, para que quien
clone el proyecto pueda platicar con el chatbot de inmediato, sin reentrenar.

**Tecnico:** lo habitual es excluir binarios del control de versiones, pero aqui
el archivo es pequeno (un modelo lineal sobre TF-IDF disperso, del orden de
cientos de kilobytes) y la rubrica valora que un compañero clone el repositorio
y lo ejecute siguiendo solo el README. Entrenar requeriria `train.csv` y unos
minutos de busqueda de hiperparametros. `metadata.json` acompana al modelo y
documenta con que versiones y parametros se genero.

### Decision 4 — `CLAUDE.md` y `PLAN_PROYECTO_CHATBOT.md` fuera del repositorio

Decision del equipo: son documentos guia de trabajo interno, no entregables.
Siguen en la carpeta local (Claude Code los lee en cada sesion) pero estan
listados en `.gitignore`.

**Consecuencia a tener presente:** si el profesor pide ver la especificacion o
como se trabajo con la herramienta de IA, habra que entregarla por separado o
reconsiderar esta decision. La informacion equivalente que si queda en el
repositorio es este archivo, el `README.md` y `docs/diseno_conversacional.md`.

### Decision 5 — Las rutas se calculan, no se escriben

**Sencillo:** `config.py` averigua donde esta el proyecto a partir de su propia
ubicacion.

**Tecnico:** `RAIZ = Path(__file__).resolve().parent.parent`. Con rutas
relativas al directorio de trabajo, el notebook (que corre desde `notebooks/`)
no encontraria `data/train.csv`. Calcularlas desde `__file__` hace que
`python -m src.modelo.entrenar`, `pytest` y el notebook resuelvan los mismos
archivos.

### Decision 6 — El umbral de confianza en `config.py` es provisional

`UMBRAL_CONFIANZA = 0.40` es un valor de respaldo documentado. En la Fase 4 el
umbral definitivo se calcula con `cross_val_predict(method="predict_proba")`
sobre train, eligiendo el que maximiza el F1 macro, y se guarda en
`modelos/metadata.json`. El gestor de dialogo debe leerlo de ahi. Separar las
dos cosas evita que una constante escrita a mano contradiga en silencio al
valor que se justifica en el reporte.

### Como se verifico

- `python3.11 -m venv .venv` y `pip install -r requirements.txt` terminan sin
  error en un entorno limpio.
- `python -c "from src.config import *"` importa y resuelve las rutas.
- `data/test.csv` **no** se creo ni se toco: lo escribe a mano un integrante que
  no haya visto `train.csv`.

## Fase 4 — Entrenamiento del clasificador

### Decisión 23 — Un solo `Pipeline`, no dos pasos sueltos

**Sencillo.** El vectorizador (lo que convierte texto en números) y el
clasificador viajan dentro de un mismo objeto que se guarda en un archivo.
Cuando el chatbot clasifica un mensaje, usa literalmente la misma maquinaria
que se usó al entrenar.

**Técnico.** `Pipeline([("caracteristicas", FeatureUnion(...)), ("clasificador", ...)])`
serializado con joblib. Si el vectorizador se ajustara por separado y se
guardara aparte, nada garantizaría que la versión cargada en la API sea la que
corresponde al clasificador cargado, ni que el `GridSearchCV` hubiera ajustado
el vocabulario dentro de cada partición. Al estar dentro del `Pipeline`, el
vocabulario se aprende solo con las cuatro quintas partes de entrenamiento de
cada partición: no hay fuga de vocabulario hacia la partición de validación.

**Descartado:** vectorizar todo el dataset una vez y después hacer validación
cruzada sobre la matriz. Es más rápido y es la fuente de fuga de datos más común
en trabajos escolares: el IDF se calcula viendo también las frases de
validación.

### Decisión 24 — Los n-gramas de caracteres se someten a búsqueda, no se dan por buenos

**Sencillo.** El plan decía usar dos vectorizadores a la vez. En vez de creerlo,
se le pidió a la búsqueda que probara también apagar el segundo, para ver si de
verdad aporta.

**Técnico.** La rejilla incluye `caracteristicas__caracteres ∈ {"drop", TfidfVectorizer(...)}`,
que es como scikit-learn desactiva un transformador de un `FeatureUnion`. Los
dos modelos eligieron conservarlo, así que el `FeatureUnion` está justificado
con datos y no por autoridad del plan. Se buscó además `min_df ∈ {1, 2}`; ganó
`min_df=1`, lo esperable con 400 frases cortas: exigir que un término aparezca
dos veces tira vocabulario útil.

### Decisión 25 — Criterio de desempate fijado antes de ver los resultados

**Sencillo.** Los dos modelos empataron casi exactamente. La regla de qué hacer
en caso de empate ya estaba escrita de antemano, así que no se eligió "el que
salió mejor" a posteriori.

**Técnico.** F1 macro 0.7420 (regresión logística) contra 0.7381 (SVM lineal
calibrada): diferencia 0.0039, por debajo del umbral de 0.01 que marca la
especificación. Se desempata por log-loss, porque el umbral de confianza del
gestor depende de que las probabilidades estén calibradas, no solo de que la
clase más probable sea correcta. Log-loss: 1.0247 contra 1.5063. Gana la SVM
calibrada. La función `elegir_modelo` implementa la regla y tiene dos pruebas
unitarias con resultados inventados, una por rama.

Que la regresión logística tenga peor log-loss pese a producir probabilidades
nativas es coherente: con `C=1` y 16 clases sobre 400 ejemplos, sus
probabilidades quedan sobreconfiadas. `CalibratedClassifierCV` ajusta una
calibración sobre los márgenes de la SVM con una validación cruzada interna de
3 particiones, y eso es justo lo que corrige.

### Decisión 26 — El umbral tau se calcula, no se escoge a ojo

**Sencillo.** El bot necesita saber a partir de qué nivel de seguridad conviene
responder y por debajo de cuál conviene preguntar. Ese número se calculó
probando todos los valores y quedándose con el mejor.

**Técnico.** `cross_val_predict(method="predict_proba")` sobre train da, para
cada frase, la probabilidad que le asignó un modelo que no la vio al entrenar.
Para cada tau de 0.05 a 0.95 se simula el comportamiento del bot: si la máxima
queda por debajo de tau, la predicción se sustituye por una etiqueta ficticia de
aclaración. El F1 macro se mide solo sobre las 16 intenciones reales con
`zero_division=0`, de modo que pedir aclaración cuenta como no acertar (baja el
recall) pero no como equivocarse de clase.

Resultado: tau = 0.30, F1 simulado 0.7544. Cae dentro del rango aceptable
(0.20–0.80) fijado de antemano, así que no se usó el respaldo de 0.40. La curva
completa queda en `metadata.json` y dibujada en `docs/figuras/curva_umbral.png`:
es plana hasta 0.40 y se desploma después.

Todo esto ocurre con train. `data/test.csv` no se abre. Una prueba
(`TestSinFugaDeDatos`) revisa el propio código fuente de la fase y falla si
`RUTA_TEST` aparece fuera de un comentario.

### Decisión 27 — El umbral vive en `metadata.json`, no en `config.py`

**Sencillo.** El número que calculó el entrenamiento se guarda junto al modelo.
Si alguien reentrena con más frases y sale otro valor, el bot lo usa solo sin
tocar código.

**Técnico.** `Clasificador` lee `umbral_confianza` y `margen_ambiguedad` de la
metadata y usa los de `config.py` únicamente como respaldo si el archivo falta.
Así el umbral queda atado al modelo que lo produjo; un `config.py` con un número
a mano se desincroniza en cuanto alguien reentrena.

### Decisión 28 — La evidencia se genera por código

**Sencillo.** Las imágenes del entrenamiento que van al reporte no son fotos de
la pantalla: las dibuja un script a partir de lo que quedó guardado. Cualquiera
puede volver a generarlas y salen idénticas.

**Técnico.** `scripts/evidencia_entrenamiento.py` lee `modelos/metadata.json`
(no reentrena) y produce las dos figuras y tres imágenes de texto con
`matplotlib`. Una foto de pantalla depende del tamaño de la ventana, del tema
de la terminal y de quién la tomó; esto es reproducible y se lee igual en papel.

`scripts/demo_clasificador.py` clasifica 15 frases y **verifica que ninguna
esté en train.csv** (comparando normalizadas) antes de imprimir nada: una demo
con las respuestas delante no demostraría nada. Esa comprobación ya obligó a
cambiar dos frases que resultaron estar en el dataset.

### Resultados de la Fase 4

| | Regresión logística | SVM lineal calibrada |
|---|---|---|
| F1 macro (CV) | 0.7420 ± 0.0232 | 0.7381 ± 0.0316 |
| Accuracy (CV) | 0.7450 ± 0.0322 | 0.7475 ± 0.0429 |
| Log-loss (CV) | 1.5063 | **1.0247** |

Modelo elegido: SVM lineal calibrada, `C=1`, `min_df=1`, con n-gramas de
caracteres. Umbral tau = 0.30. Inferencia: 1.98 ms por frase. 102 pruebas en
verde.

Detalle y lectura de los números: `docs/evidencia/EVIDENCIA.md`.

### Siguiente paso

Fase 5: `src/dialogo/`. El clasificador ya entrega intención, probabilidades y
las banderas de baja confianza y ambigüedad; el detector de temas y la base de
conocimiento están desde la Fase 3. Falta `EstadoConversacion` y las nueve
reglas R1–R9 que deciden, con esas tres piezas, qué responder.
