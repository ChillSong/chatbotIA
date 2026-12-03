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

### Siguiente paso

Fase 1: `docs/diseno_conversacional.md`, con el significado preciso de cada una
de las 16 intenciones, los 20 temas, cinco conversaciones de ejemplo y los casos
de aclaracion.

---

## Fase 1 — Diseño conversacional

**Fecha:** 2 de diciembre de 2026
**Entregable:** `docs/diseno_conversacional.md` (479 líneas)

### Qué se definió

El significado operativo de las 16 intenciones, los 22 temas con sus
sinónimos, las 9 reglas de contexto, 5 conversaciones de ejemplo y los 6 casos
de aclaración.

### Decisión 7 — Intención y tema son independientes

**Sencillo:** el bot resuelve dos preguntas distintas sobre cada mensaje: *qué*
quiere saber el usuario y *de qué* habla. "¿Qué es la RAM?" y "¿Qué es la IA?"
piden lo mismo (una definición) sobre cosas distintas.

**Técnico:** es la decisión de diseño más importante del proyecto. Con 16
intenciones y 22 temas se cubren hasta 352 combinaciones entrenando solo 16
clases. Si la intención y el tema fueran una sola etiqueta, habría 352 clases
con menos de 2 ejemplos cada una y el clasificador sería inútil.

**Consecuencia directa sobre el dataset:** las frases de una intención deben
repartirse entre muchos temas, o el modelo aprende atajos falsos del tipo
"ENIAC = historia". Esto es lo que mide la sección 5 de
`scripts/revisar_dataset.py`.

### Decisión 8 — El tema se busca en un diccionario, no se aprende

**Sencillo:** la lista de temas es cerrada y conocida, así que basta buscar
sinónimos. No hace falta entrenar nada.

**Técnico:** un clasificador de 22 clases con 400 frases daría peor resultado
que una búsqueda por sinónimos, y sería imposible de corregir: agregar un tema
exigiría reentrenar en lugar de editar un JSON. Se usan dos mecanismos en
orden: coincidencia exacta de sinónimo (probando primero los de varias
palabras, para que "tarjeta gráfica" le gane a "gráfica") y coincidencia
aproximada con `difflib` (cutoff 0.85, solo tokens de 4 caracteres o más) para
tolerar erratas como "procesadr".

**Alternativa descartada:** un segundo clasificador supervisado para el tema.
Más costoso de entrenar, más difícil de explicar y menos preciso en este
tamaño de datos.

### Decisión 9 — `fuera_dominio` usa dos mecanismos, no uno

**Sencillo:** una clase entrenada para los casos típicos, y un umbral de
confianza para los casos raros.

**Técnico:** un clasificador de 16 clases siempre devuelve una de las 16, por
equivocado que esté. La clase `fuera_dominio` atrapa lo que se parece a sus
ejemplos de entrenamiento; el umbral (`max P < τ` → pedir aclaración) atrapa lo
que no se parece a nada. Ninguno basta solo: sin la clase, toda pregunta rara
pediría aclaración en vez de explicar el límite; sin el umbral, una frase
disparatada recibiría una respuesta segura y equivocada. En el reporte se
justifica por qué se usan los dos.

### Decisión 10 — Las confusiones esperadas se anotaron antes de entrenar

Se escribieron 7 hipótesis de confusión (`tipos`↔`ejemplos`,
`definicion`↔`utilidad`, `historia`↔`dato_curioso`, `actualidad`↔`historia`...)
**antes** de ver cualquier resultado. Así el análisis de errores de la Fase 7
es una prueba de hipótesis y no una lectura improvisada de la matriz de
confusión.

### Corrección detectada

El plan habla de "20 temas", pero la lista de identificadores de la
especificación contiene **22**. Se respeta la lista de identificadores, que es
la que usa el código, y se anotó la discrepancia en el documento.

---

## Fase 2 — Dataset de entrenamiento

**Fecha:** 2 de diciembre de 2026
**Entregables:** `data/train.csv` (400 frases), `scripts/revisar_dataset.py`,
`data/DATASET.md`, `docs/instrucciones_test.md`, `data/train.xlsx`

### Qué se construyó

| Archivo | Contenido |
|---|---|
| `data/train.csv` | 400 frases, 16 intenciones × 25 exactas |
| `scripts/revisar_dataset.py` | 5 revisiones de calidad, con código de salida |
| `data/DATASET.md` | Procedencia, etiquetas, hallazgos y distribución |
| `docs/instrucciones_test.md` | Hoja autocontenida para escribir `test.csv` sin ver `train.csv` |
| `scripts/exportar_excel.py` | `train.csv` ↔ `train.xlsx` para revisar en equipo |
| `src/nlp/stopwords_es.py` | 112 palabras vacías propias + 86 protegidas |
| `src/nlp/preprocesamiento.py` | `normalizar()` y `tokenizar()` |
| `data/conocimiento/temas.json` | 22 temas, 160 sinónimos |
| `src/conocimiento/detector_temas.py` | Detector exacto + aproximado |
| `tests/test_preprocesamiento.py`, `tests/test_detector_temas.py` | 43 pruebas |

### Decisión 11 — Se adelantaron piezas de las Fases 3 y 4

El script de revisión necesita normalizar texto y detectar temas para medir la
variedad de temas por intención, que es el requisito central de la Fase 2. Se
construyeron por eso `stopwords_es.py`, `preprocesamiento.py`, `temas.json` y
`detector_temas.py`, que el plan sitúa en las Fases 3 y 4.

**Por qué, y no un normalizador propio dentro del script:** duplicar la lógica
de limpieza en dos lugares garantiza que se desincronicen. El script mediría la
calidad del dataset con reglas distintas de las que usará el modelo, y sus
conclusiones dejarían de valer.

### Decisión 12 — Las palabras que distinguen intenciones NO son palabras vacías

**Sencillo:** "para" y "por" parecen palabras de relleno, pero son justo las que
separan "¿qué es la GPU?" de "¿para qué sirve la GPU?".

**Técnico:** `definicion` y `utilidad` son las dos clases que más se confunden,
y lo único que las separa léxicamente son las interrogativas y las
preposiciones de finalidad. Una lista de palabras vacías genérica del español
las borraría y haría las dos clases indistinguibles. Por eso
`stopwords_es.py` define además `PALABRAS_PROTEGIDAS` (86 palabras:
interrogativas, *para*, *por*, *diferencia*, *tipos*, *ejemplo*, *no*,
*algo*...) y `tests/test_preprocesamiento.py` falla si alguna aparece en las
dos listas.

Esa prueba ya sirvió: `eres` estaba en las dos. Es la señal más fuerte de
`sobre_el_bot` ("¿eres ChatGPT?"), así que salió de las palabras vacías.

### Decisión 13 — La ñ se conserva al quitar acentos

**Técnico:** el procedimiento normal (`NFD` y filtrar la categoría Unicode
`Mn`) convierte "año" en "ano". Se exceptúa la tilde combinante `U+0303` y se
recompone con `NFC`. Hay una prueba específica para esto.

### Decisión 14 — Los casi-duplicados se miden en dos escalas

**Sencillo:** dos frases pueden compartir casi todas sus letras y aun así pedir
cosas distintas.

**Técnico:** la primera versión del script solo comparaba caracteres con
`difflib.SequenceMatcher` y marcó como contradictorios 4 pares que no lo eran:
"cómo funciona internet" [`funcionamiento`] y "cómo nació internet"
[`historia`] comparten el 88 % de sus caracteres, pero difieren exactamente en
la palabra que decide la intención. Se agregó el **índice de Jaccard sobre
tokens significativos**, y ahora una pareja solo se marca como contradictoria
si se parece en las dos medidas. Las que se parecen en caracteres pero no en
palabras se reportan aparte como **pares de frontera**, que son deseables.

Esos 4 pares son la justificación empírica del `FeatureUnion`: el TF-IDF de
palabras es lo único que los separa, y el de caracteres es lo único que acierta
en "komo funciona la ram". Se necesitan los dos.

### Hallazgos del script y qué se corrigió

| Hallazgo | Corrección |
|---|---|
| `"hola"` y `"¿hola?"` normalizan igual | `"¿hola?"` → `"qué gusto saludarte"` |
| `"¿cómo funcionas?"` [`sobre_el_bot`] a 0.96 de `"¿cómo funciona?"` [`funcionamiento`]: solo las separaba una **s** | → `"¿tú cómo funcionas?"` |

Tras las correcciones el script termina con código 0.

### Resultado medido

- 400 frases, 25 exactas por intención: clases perfectamente balanceadas.
- **0** duplicados y **0** pares contradictorios.
- **22 de 22** temas del dominio aparecen en el dataset.
- Concentración máxima de un tema dentro de una intención de contenido: **29 %**
  (`diferencias` en `almacenamiento`), por debajo del límite de 35 %.
- **231 de 400** frases no mencionan ningún tema, a propósito: son las que
  entrenan las reglas de contexto R3 y R6.
- 7 frases de `fuera_dominio` mencionan temas del dominio ("mi teclado no
  escribe"), para que el modelo no aprenda "si menciona un componente, es del
  dominio".

### Decisión 15 — El Excel no es la fuente de verdad

`data/train.xlsx` existe para que el equipo revise las frases con comodidad,
con los temas detectados ya calculados y una columna de observaciones. Pero el
entrenamiento lee **siempre** `data/train.csv`.

`scripts/exportar_excel.py --importar` devuelve los cambios al CSV escribiendo
las líneas a mano, con comillas solo en la columna de texto. `to_csv` no
permite entrecomillar una columna y no otra, y tanto `QUOTE_MINIMAL` como
`QUOTE_ALL` cambiaban el estilo del archivo: el viaje de ida y vuelta producía
un diff de 400 líneas sin que hubiera cambiado una sola frase. Verificado: el
roundtrip ahora es idéntico byte a byte.

### Lo que NO se hizo, y es el bloqueo actual

**`data/test.csv` no existe.** No lo puede escribir Claude Code ni nadie que
haya visto `train.csv`: generarlo a partir de las mismas ideas contaminaría la
evaluación final y las métricas del reporte saldrían infladas. Es el único
entregable que bloquea la Fase 7.

`docs/instrucciones_test.md` es una hoja autocontenida para que un integrante
lo escriba sin abrir `train.csv`: formato, las 16 etiquetas, las 4
distinciones que más se confunden, la lista de temas, 6 reglas de redacción y
una plantilla para rellenar. Son 80-96 frases, 1 o 2 horas.

### Honestidad sobre el proceso

Las 400 frases fueron **propuestas por un modelo de lenguaje y revisadas por el
equipo**, no escritas una por una a mano. Está declarado en `DATASET.md` §2,
con el riesgo que introduce (frases más uniformes y gramaticales que el uso
real, es decir un dataset posiblemente más fácil) y cómo se compensa: `test.csv`
lo escribe una persona a mano. La diferencia entre las métricas de validación
cruzada y las de prueba mide ese riesgo, y se comenta en el reporte.

Ningún modelo de lenguaje clasifica, responde ni etiqueta en el sistema. El
clasificador se entrena desde cero con estas frases.

### Siguiente paso

Fase 3: `respuestas.json`, `comparaciones.json` y `generales.json`. `temas.json`
ya está hecho. Después, Fase 4: el entrenamiento.

---

## Fase 3 — Base de conocimiento

**Fecha:** 2 de diciembre de 2026
**Entregables:** `respuestas.json`, `comparaciones.json`, `generales.json`,
`CONOCIMIENTO.md`, `src/conocimiento/base.py`, 39 pruebas nuevas

### Qué se construyó

| Archivo | Contenido |
|---|---|
| `data/conocimiento/respuestas.json` | 22 temas, 107 combinaciones tema+intención, **321 variantes** |
| `data/conocimiento/comparaciones.json` | 16 pares, 48 variantes |
| `data/conocimiento/generales.json` | 14 claves, 42 variantes |
| `data/conocimiento/CONOCIMIENTO.md` | Inventario, criterios de redacción, qué falta verificar y con qué fuentes |
| `src/conocimiento/base.py` | `BaseConocimiento` y `RegistroDeUso` |
| `tests/test_base_conocimiento.py` | 39 pruebas: integridad del contenido y comportamiento de la clase |

**411 respuestas escritas a mano en total.** Se superan los mínimos: cada tema
tiene `definicion` más 2 intenciones (el promedio real es casi 5), hay 16
comparaciones contra un mínimo de 10, y las 11 claves generales obligatorias
están completas.

### Decisión 16 — El contenido vive en JSON, no en código

**Sencillo:** corregir una respuesta o agregar un tema es editar un archivo de
texto. No hay que tocar Python ni reentrenar nada.

**Técnico:** el clasificador aprende a reconocer **intenciones**, que es un
problema de aprendizaje; el contenido de las respuestas es un **dato**. Separar
las dos cosas significa que un integrante sin acceso al código puede mejorar
las respuestas, y que un cambio de contenido no puede romper el modelo.
`BaseConocimiento` es la única puerta de entrada a esos archivos: el gestor de
diálogo le pregunta a ella y nunca abre un JSON por su cuenta.

### Decisión 17 — Las claves de comparación se ordenan alfabéticamente

**Sencillo:** la comparación entre RAM y disco duro se guarda una sola vez, no
dos.

**Técnico:** `clave_par()` ordena los dos ids antes de unirlos con `|`, así que
"RAM y disco" y "disco y RAM" producen la misma clave `almacenamiento|ram`. Sin
eso habría que guardar los 16 pares dos veces, o arriesgarse a que la mitad de
las preguntas no encontraran respuesta. Hay una prueba que falla si una clave
del JSON no está ordenada, porque una clave mal ordenada queda **inalcanzable**
sin dar ningún error visible.

### Decisión 18 — `RegistroDeUso` evita repetir variantes

**Sencillo:** el bot recuerda qué respuestas acaba de dar y escoge otra.

**Técnico:** la especificación pide 3 variantes por combinación. Si se eligiera
al azar entre las 3, repetiría la misma una de cada tres veces. `RegistroDeUso`
recuerda las últimas `MEMORIA_VARIANTES` (2) usadas por clave y las evita
mientras queden otras; al agotarlas, reinicia el registro de esa clave. Usa un
`random.Random` con semilla fija, de modo que la elección es reproducible y se
puede escribir una prueba sobre ella.

### Decisión 19 — El bot se explica a sí mismo como ejemplo

En `inteligencia_artificial.funcionamiento`,
`aprendizaje_automatico.funcionamiento`, `ia_generativa.utilidad` y las claves
`sobre_el_bot`, el bot usa su propio funcionamiento como caso de estudio:

> "Yo recibí 400 frases de ejemplo, cada una con su etiqueta. (…) Eso es todo:
> no entiendo lo que dices, calculo a qué categoría se parece más."

Es deliberado y es el momento más valioso de la demo: permite explicar la
diferencia entre un clasificador TF-IDF y un modelo de lenguaje señalando el
sistema que está en pantalla. Una prueba verifica que `sobre_el_bot` mencione
que es un clasificador y niegue ser un modelo de lenguaje.

### Decisión 20 — Se desmienten mitos a propósito

Varias respuestas corrigen afirmaciones muy repetidas y falsas o exageradas:
que internet se diseñó para sobrevivir a un ataque nuclear, que una computadora
cuántica prueba todas las respuestas a la vez, que el ENIAC fue sin matices la
primera computadora, que la ley de Moore es una ley física, y que internet y la
web son lo mismo. Un tutor que repite mitos hace daño, y estos son justo los que
un profesor puede preguntar.

### Decisión 21 — Desviación consciente del criterio de longitud

La especificación pide respuestas **de 2 a 4 oraciones**. La prueba automática
acepta **de 1 a 5 oraciones y de 22 a 75 palabras**, y es una desviación
consciente, no un descuido.

El motivo: 47 respuestas de `tipos` y `ejemplos` son enumeraciones, y en
español natural una enumeración es una sola oración larga. Partirla para
cumplir la letra de la regla produce frases peores ("Hay tres tipos. Son A, B y
C.") que la enumeración con punto y coma. Se decidió cumplir el **propósito** de
la regla (ni escueta ni muro de texto) y medirlo en palabras, que es lo que de
verdad protege de los dos extremos. Queda documentado en `CONOCIMIENTO.md` §5.

Las dos respuestas que sí estaban genuinamente cortas (17 y 20 palabras) se
reescribieron.

### Lo que las pruebas encontraron

| Hallazgo | Corrección |
|---|---|
| Clave de intención inventada: `diferencias_con_este_bot` en `ia_generativa`. El clasificador solo puede producir una de las 16 intenciones, así que ese contenido era **inalcanzable** | Retirada; su contenido pasó a `generales.sobre_el_bot_vs_llm` |
| `inteligencia_artificial.actualidad[2]` no llevaba referencia temporal, lo que viola la regla del proyecto | Se le agregó "a finales de 2026" |
| 4 respuestas por debajo del mínimo de palabras | Reescritas |

### Verificación pendiente: 119 marcas de `[VERIFICAR]`

**119 de las 411 variantes (29 %) están marcadas.** La marca significa que
contienen una fecha, una cifra o una afirmación histórica que un humano debe
confirmar con fuentes.

Dos pruebas automáticas lo vigilan: una falla si un texto tiene un año concreto
sin marcar, y otra falla si una respuesta de `actualidad` no lleva `[VERIFICAR]`
o no lleva referencia temporal explícita.

`CONOCIMIENTO.md` §4 trae el procedimiento, el orden de preferencia de fuentes
(primarias, museos e instituciones, libros de texto establecidos, y wikis solo
como punto de partida) y una tabla vacía para registrar cada verificación.
**Ninguna de las 119 se ha verificado todavía.** Las marcas que queden el día
de la entrega son honestas: dicen "esto no lo hemos corroborado", que es mejor
que afirmarlo sin respaldo.

### Decisión 22 — Tres claves generales añadidas

A las 11 obligatorias se sumaron `aclaracion_opciones` (regla R5: "¿quieres X o
Y?"), `sin_comparacion` (regla R7: el par no existe) y `sobre_el_bot_vs_llm`.
Las dos primeras las necesitan reglas del gestor que no tenían clave propia en
la especificación; sin ellas, R5 y R7 no tendrían con qué responder.

### Siguiente paso

Fase 4: `src/modelo/entrenar.py`. El preprocesamiento ya está hecho desde la
Fase 2, así que falta construir el `Pipeline` con el `FeatureUnion`, comparar
regresión logística contra SVM lineal calibrada con `GridSearchCV`, calcular el
umbral de confianza con `cross_val_predict` sobre train y guardar
`pipeline.joblib` y `metadata.json`.
