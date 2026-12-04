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

## Fase 5 — Gestor de diálogo

### Decisión 29 — El estado vive aparte del gestor

**Sencillo.** El bot no recuerda nada por sí mismo: la memoria de cada
conversación está en un objeto separado. El gestor la recibe, la lee y la
actualiza, pero no la guarda.

**Técnico.** `EstadoConversacion` es una `dataclass` y `GestorDialogo` no tiene
estado propio. Eso permite que la API atienda a muchos usuarios a la vez con un
solo gestor y un diccionario `sesion_id -> estado`, y que las pruebas
construyan el estado exacto que quieren probar sin simular los turnos previos.

Detalle que parece menor y no lo es: `fijar_tema` no pisa `tema_anterior`
cuando el tema no cambia. Si lo hiciera, dos preguntas seguidas sobre la RAM
dejarían `tema_anterior = "ram"`, y el siguiente "¿en qué se diferencian?"
compararía la RAM consigo misma.

### Decisión 30 — R7 se evalúa antes que R6

**Sencillo.** `diferencias` necesita dos temas; las demás intenciones, uno. Si
se tratara como las demás, el bot buscaría un solo tema y la comparación
quedaría coja.

**Técnico.** La tabla de la especificación numera R6 antes que R7, pero R6
cubre "intención de contenido sin tema" y `diferencias` es una intención de
contenido. Aplicada antes, R6 tomaría `tema_actual` como único tema y entregaría
la comparación a R8 por combinación inexistente. En el código `diferencias`
tiene su rama propia, evaluada primero, y R6 la excluye explícitamente.

### Decisión 31 — La elipsis no puede depender solo del umbral

**Sencillo.** El plan decía: si el bot no está seguro y el usuario nombró un
tema, se hereda la pregunta anterior. Al probarlo con el modelo real resultó que
el bot sí está seguro… y se equivoca.

**Técnico.** `"¿y la RAM?"` se clasifica como `diferencias` con **0.42**, por
encima de tau = 0.30, porque train.csv contiene varias elipsis de comparación
que empiezan igual (`"y ¿en qué se diferencian?"`). El modelo está seguro y
equivocado, y el umbral no lo atrapa: R3 nunca se dispararía y el escenario 3 de
la sección 10 de la especificación fallaría.

La condición de R3 se amplió: se dispara si hay poca confianza **o** si el
mensaje es una *elipsis pura*. Un mensaje es elipsis pura cuando, al quitarle
las stopwords, no queda nada más que las palabras del tema. `"y la RAM"` deja
`["ram"]`: cero sobrantes, es elipsis. `"hablemos de la GPU"` deja
`["hablemos", "gpu"]`: hay un verbo que el clasificador sí puede aprovechar, y
no se considera elipsis.

Esto es una regla escrita a mano por encima del modelo, y conviene decirlo
claro: es una desviación de la especificación, justificada por evidencia, no un
arreglo silencioso. La alternativa —añadir frases de elipsis a train.csv y
reentrenar— es mejor a largo plazo, pero el dataset lo revisó el equipo y está
cerrado.

### Decisión 32 — Una aclaración que no se resuelve se descarta

**Sencillo.** Si el bot pregunta algo y el usuario contesta otra cosa, el bot no
insiste: atiende lo nuevo.

**Técnico.** Mantener la pendiente produciría un bucle en el que el bot repite
la misma pregunta y la conversación no avanza. Si R2 no puede completarla, se
borra y el mensaje sigue por las reglas normales.

### Decisión 33 — No todo mensaje con un tema contesta a la pregunta del bot

**Sencillo.** El bot preguntó "¿de qué tema?" y el usuario escribió "¿cuánto
cuesta un procesador bueno?". Menciona el procesador, pero no es una respuesta:
es una pregunta de precios, fuera del dominio.

**Técnico.** Primera versión: R2 daba por resuelta la pendiente en cuanto
detectaba un tema. La demostración mostró que entonces el bot contestaba con el
funcionamiento de la CPU a una pregunta de precios. `_puede_completar` acepta el
mensaje si es una elipsis pura ("del procesador"), si el clasificador no está
seguro (lo normal en respuestas de dos palabras) o si ve una intención de
contenido; y lo rechaza cuando el clasificador reconoce con confianza otra cosa.
Con eso, la pregunta de precios cae en `fuera_dominio`, que es lo correcto.

### Decisión 34 — Una clave general más: `aclaracion_comparacion`

La especificación describe el caso "comparación incompleta" ("¿con qué quieres
comparar la RAM?") pero no le da clave en `generales.json`. Se añadió con tres
variantes, igual que en la Fase 3 con `aclaracion_opciones` y `sin_comparacion`.
Son 15 claves y 45 variantes.

### Decisión 35 — Dos niveles de prueba, con dos clasificadores distintos

**Sencillo.** Las reglas se prueban con un clasificador de mentira que dice
exactamente lo que la prueba quiera; las conversaciones completas, con el modelo
de verdad.

**Técnico.** `tests/test_gestor.py` inyecta un `ClasificadorFalso`. Si usara el
modelo real, una mejora del modelo podría romper una prueba sin que ninguna
regla hubiera cambiado, y una regla rota podría pasar inadvertida porque el
modelo acertó por otro camino. `tests/test_conversaciones.py` sí usa el
`pipeline.joblib` real y recorre los seis escenarios de la sección 10, con una
comprobación que falla si alguna frase de la prueba está en train.csv. Esa
comprobación ya obligó a cambiar cuatro frases.

### Limitaciones conocidas al terminar la Fase 5

Salieron de probar el bot real, no de suponer. Están en el reporte porque un
trabajo que solo enseña lo que sale bien no es una evaluación.

| Mensaje | Qué hace | Por qué |
|---|---|---|
| "hablemos de la GPU" | `reiniciar` (0.38) | train.csv tiene "cambiemos de tema" como reinicio; comparten la forma "hablemos/cambiemos de X" |
| "¿qué sabes del ENIAC?" | `capacidades` (0.71) | "qué sabes" es casi literalmente cómo se pregunta por las capacidades del bot |
| "¿qué es exactamente el procesador?" | poca confianza (0.23) | "exactamente" no aparece en train.csv y los n-gramas de caracteres lo acercan a otras clases |

Las tres son fallos del clasificador, no del gestor, y las tres se arreglarían
con más frases de entrenamiento. En las tres, el bot responde algo razonable:
reinicia, se describe o pide aclaración. Ninguna inventa información.

## Fase 6 — API, frontend y consola

### Decisión 36 — Tres interfaces sobre el mismo núcleo

**Sencillo.** El bot se puede usar de tres maneras: por consola, por una página
web o llamando directamente al servidor. Las tres hablan con el mismo código:
ninguna tiene lógica propia de conversación.

**Técnico.** `api/main.py`, `frontend/` y `cli.py` son adaptadores. Ninguno sabe
qué son las intenciones ni las reglas: piden `GestorDialogo.responder()` y
pintan lo que devuelve. Una prueba
(`TestSeparacionDeCapas::test_el_nucleo_no_importa_la_api`) recorre los archivos
de `src/` y falla si alguno importa `api` o `cli`, que es la regla 5 del
proyecto comprobada automáticamente en vez de prometida.

Ventaja práctica el día de la demostración: si el navegador falla, la consola
sigue funcionando y se puede enseñar lo mismo.

### Decisión 37 — El modelo se carga al arrancar el servidor, no en la primera petición

**Sencillo.** Cargar el modelo tarda un segundo. Se hace al encender el
servidor, para que el primer usuario no espere.

**Técnico.** Se usa el `lifespan` de FastAPI. Además, si el `pipeline.joblib`
faltara, el servidor avisa al arrancar en vez de romperse a mitad de una
conversación delante del profesor.

### Decisión 38 — Las sesiones viven en un diccionario, con límite

**Sencillo.** El servidor recuerda cada conversación en memoria. Si se apaga,
se pierden.

**Técnico.** `dict[sesion_id, EstadoConversacion]`, como pide la
especificación. Es una limitación consciente y documentada: con varios procesos
de uvicorn cada uno tendría su propio diccionario, y un reinicio borra todo.
Una versión real usaría Redis.

Se añadió algo que la especificación no pedía y que conviene justificar: un
límite de 500 sesiones, descartando la más antigua. Sin él, un cliente que
genere un `sesion_id` nuevo por mensaje haría crecer la memoria del servidor sin
fin. Son seis líneas y evitan que la demostración se quede sin memoria.

### Decisión 39 — El frontend no usa ningún framework

**Sencillo.** La página es HTML, CSS y JavaScript a secas. Se abre y funciona.

**Técnico.** No hay React, ni Vue, ni paso de compilación, ni `node_modules`.
El proyecto se evalúa por reproducibilidad: un compañero clona el repositorio y
abre la página. Añadir un framework significaría añadir Node, un `package.json`
y un build, para una interfaz de un cuadro de texto y una lista de mensajes.

Detalle de seguridad: los mensajes se insertan con `textContent`, nunca con
`innerHTML`. Si una respuesta trajera un `<`, se mostraría como texto en vez de
interpretarse como HTML.

### Decisión 40 — La casilla de depuración es parte de la interfaz, no un extra

**Sencillo.** Una casilla muestra, debajo de cada respuesta, qué intención
detectó el bot, con qué probabilidad y qué regla aplicó.

**Técnico.** `POST /chat?debug=true` devuelve el diccionario completo. Es la
forma de enseñar en la presentación que detrás hay un clasificador con
probabilidades y un conjunto de reglas, y no un modelo generativo. Sin
`?debug=true` el campo viaja vacío: el usuario final no lo necesita.

### Decisión 41 — CORS con una lista de orígenes, no con `*`

El frontend se sirve en el puerto 5500 y la API en el 8000; para el navegador
son orígenes distintos y sin CORS bloquearía las peticiones. Se listan los
cuatro orígenes locales en vez de abrir a `*`, que es el reflejo que hay que
evitar aunque aquí la diferencia práctica sea nula.

### Un error que encontraron las pruebas

El JSON de depuración llevaba `np.str_('definicion')` en vez de `definicion`.
scikit-learn devuelve las clases como `numpy.str_`, y ese tipo se arrastraba
desde el clasificador hasta la respuesta HTTP y el estado del diálogo. Se
convierten a `str` al cargar el modelo, y una prueba
(`test_el_debug_es_json_valido_y_no_trae_tipos_de_numpy`) lo vigila.

## Fase 7 — Notebook y evaluación final

Esta fase se entrega **completa y a la espera de un solo archivo**:
`data/test.csv`, que escribe a mano un integrante del equipo. El código de
evaluación está escrito y probado; el cuaderno corre de principio a fin. En
cuanto el archivo exista, la última celda produce los resultados finales sin
tocar nada más.

### Decisión 42 — Los dos modelos se guardan, no solo el ganador

**Sencillo.** La especificación pide las matrices de confusión de **los dos**
clasificadores. Si solo se guardara el ganador, habría que volver a entrenar el
otro para dibujarla.

**Técnico.** `entrenar.py` guarda ahora cada candidato con sus mejores
hiperparámetros en `modelos/comparacion/<nombre>.joblib`, además del elegido en
`modelos/pipeline.joblib`. `evaluar.py` recorre esa carpeta. Reentrenar para
evaluar sería reproducible, pero evaluar un modelo que no es exactamente el que
se comparó introduce una diferencia sutil y evitable.

### Decisión 43 — `evaluar.py` se probó sin gastar el conjunto de prueba

**Sencillo.** El programa de evaluación se ejecuta una sola vez en todo el
proyecto, el día de la entrega. Si tuviera un error, se descubriría en el peor
momento posible. Así que se probó con un archivo falso.

**Técnico.** `tests/test_evaluar.py` construye un `test.csv` inventado de diez
frases en un directorio temporal y redirige ahí las salidas. Comprueba que el
programa corre de principio a fin, que dibuja una matriz por modelo, que la
lista de errores contiene solo fallos y que el resumen JSON coincide con lo
devuelto. Las métricas de ese archivo falso no significan nada y no se miran:
lo que se prueba es la tubería, no el modelo.

Esto **no** viola la regla 1: `data/test.csv` no se abre, no se crea y no se
lee. Una prueba verifica además que ningún módulo de `src/` fuera de
`evaluar.py` menciona `RUTA_TEST`.

### Decisión 44 — El cuaderno usa el código del proyecto, no una copia

**Sencillo.** El cuaderno importa las funciones de `src/` en vez de repetirlas.
Lo que se ve ahí es exactamente lo que ejecuta el chatbot.

**Técnico.** Es la diferencia entre un cuaderno que documenta el proyecto y uno
que es un proyecto paralelo que se desincroniza en cuanto alguien cambia algo.
`Restart & Run All` tarda unos 11 segundos y vuelve a hacer la búsqueda en
rejilla completa: los números del cuaderno no están copiados a mano.

El cuaderno **no sobrescribe** `modelos/pipeline.joblib`. Ejecutarlo no puede
cambiar el modelo que usa el chatbot.

### Decisión 45 — Las matrices de la sección 6 son de validación cruzada, no de prueba

**Sencillo.** El cuaderno enseña qué confunde el clasificador antes de llegar al
conjunto de prueba. Esas matrices salen de la validación cruzada sobre
entrenamiento.

**Técnico.** `cross_val_predict`: cada predicción la hizo un modelo que no vio
esa frase, así que son honestas y sirven para entender los errores mientras
todavía se puede actuar. Las matrices sobre test están en la última celda y son
otra cosa: la medición final, que no retroalimenta ninguna decisión.

La sección 6 contrasta además las confusiones observadas contra las **siete
hipótesis registradas antes de entrenar** en `docs/diseno_conversacional.md`
§7. Eso convierte el análisis de errores en una prueba de hipótesis en vez de
una lectura improvisada; `evaluar.py` repite el mismo contraste sobre test.

### Decisión 46 — Sin `test.csv`, el cuaderno termina igual

La última celda captura el `SystemExit` de `evaluar()` e imprime la explicación.
Si fallara, el cuaderno no cumpliría "corre de principio a fin con Restart &
Run All", que es el criterio de terminación de la fase. Tal como está, corre
hoy y producirá los resultados finales en cuanto exista el archivo, sin cambiar
una línea.

## Fase 8 — Documentación final

### Decisión 47 — Las conversaciones de ejemplo las genera un programa

**Sencillo:** el archivo con las conversaciones de muestra no se escribió a
mano: un programa habla con el bot y copia lo que contestó.

**Técnico:** `scripts/generar_conversaciones.py` ejecuta los seis escenarios de
la sección 10 de la especificación contra `GestorDialogo` y escribe
`docs/conversaciones_ejemplo.md` con la respuesta literal de cada turno, la
regla aplicada, la intención y su probabilidad. Un archivo escrito a mano se
desincroniza en el primer reentrenamiento y nadie se entera. Este se regenera
con un comando.

**Alternativa descartada:** redactarlo. Más rápido de escribir y más barato de
mantener solo mientras nadie compruebe que el bot responde eso.

### Decisión 48 — Tres frases del guion se cambiaron porque estaban en train.csv

El propio guardián del script las encontró: `"¿qué es la memoria RAM?"`,
`"¿qué es un sistema operativo?"` y `"¿qué es la CPU?"` son frases de
entrenamiento. Se sustituyeron por paráfrasis verificadas como ausentes. Una
conversación de ejemplo hecha con frases que el modelo ya vio no demuestra
nada.

Al revisar los resultados se cambiaron además dos frases que exhibían
debilidades conocidas en lugar del comportamiento que el escenario quiere
mostrar (`"no entiendo que significa eso de la RAM"` se va a `fuera_dominio`;
la comparación hardware–sistema operativo no existe en la base). Las dos
debilidades quedaron anotadas en la tabla de limitaciones del README y del
reporte, no escondidas.

### Decisión 49 — La matriz de confusión del reporte es de validación cruzada

**Sencillo:** se puede analizar qué confunde el modelo sin tocar el examen
final.

**Técnico:** `scripts/figura_matriz_cv.py` usa `cross_val_predict` sobre
`train.csv` (5 particiones, semilla 42) y produce
`docs/figuras/matriz_confusion_cv.png` y `docs/evidencia/reporte_cv.txt`. Cada
predicción la hizo un modelo que no vio esa frase, así que la matriz es
honesta, y `data/test.csv` sigue intacto. El hallazgo: las dos clases que
fallan (`definicion`, F1 0.387; `fuera_dominio`, F1 0.200) son las dos clases
"de todo lo demás", una por vocabulario genérico y la otra por estar definida
por exclusión.

### Decisión 50 — Los totales de la base de conocimiento se corrigieron a 414

`CONOCIMIENTO.md` y el README decían 411 respuestas y "14 claves generales".
Un recuento por programa da 321 + 48 + 45 = **414**, con 15 claves generales:
en la Fase 5 se agregó una clave y nadie actualizó la cuenta. Las cifras del
reporte salen del recuento, no de la memoria.

### Decisión 51 — El reporte se construye sobre la plantilla, no se imita

**Sencillo:** el documento de entrega se arma metiendo el texto dentro de la
plantilla institucional, en lugar de copiar su diseño en un archivo nuevo.

**Técnico:** `reporte/construir_docx.py` descomprime
`Plantilla_Imagen_Corporativa (1).docx`, rellena las marcas de la portada,
traduce `reporte/reporte.md` a WordprocessingML reutilizando los estilos de la
propia plantilla (`Heading1`–`Heading6`, `BloqueDestacado`, `ListParagraph`) e
inserta el cuerpo antes del `sectPr` final, de modo que el encabezado, el pie
y los logos se conservan sin tocarlos. Las figuras se registran en
`document.xml.rels`. La carpeta `reporte/` entera está en `.gitignore`, junto
con la plantilla.

**Alternativa descartada:** escribir el documento a mano en Word. Pierde la
trazabilidad de las cifras: aquí los números del reporte se copian de
`metadata.json` y de las salidas de los scripts.

### Siguiente paso

Lo único que falta es **`data/test.csv`**: lo escribe a mano un integrante que
no haya visto `train.csv`, siguiendo `docs/instrucciones_test.md` (1–2 horas).
Después, `python -m src.modelo.evaluar` llena la sección 14.4 del reporte con
las métricas finales y las matrices de confusión sobre datos nuevos.

Queda pendiente también verificar las 119 marcas `[VERIFICAR]` de la base de
conocimiento, empezando por el bloque de historia.

## 52. El cuaderno detecta Colab y explica como darle el proyecto

El enunciado pide que el notebook sea compatible con Jupyter **o** Google Colab.
Colab abre solo el `.ipynb`, sin `src/`, asi que los imports fallaban con un
`ModuleNotFoundError` que no dice que hacer. La celda de rutas ahora detecta
Colab, busca el proyecto en `/content` y, si no esta, se detiene con las
instrucciones de clonado o descompresion. El README las repite en la seccion
"Ejecutar el cuaderno en Google Colab".

Se descarto subir el proyecto a PyPI o usar `pip install -e` desde el cuaderno:
mas piezas que explicar para el mismo resultado.

Verificado con ejecucion completa sin intervencion:
`jupyter nbconvert --to notebook --execute notebooks/experimentacion.ipynb`
corre las 40 celdas en unos 9 segundos, 0 errores. Las salidas guardadas en el
repositorio son las de esa ejecucion.
