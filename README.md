# CompuGuia

Chatbot tutor especializado en **introduccion a la computacion**: fundamentos,
componentes, historia y actualidad (incluida la inteligencia artificial).

Proyecto de la materia de Inteligencia Artificial, Ingenieria en Computacion,
FES Aragon (UNAM).

Equipo: Antonio Jair Garcia Vargas (422018630) y Ariadna Gochi Gutierrez
(320203307). Profesor: Victor Manuel Sanchez Sanchez.

## Que hace y como

El componente de IA es un **clasificador de intenciones supervisado entrenado
por el equipo**. No se usan modelos de lenguaje ni APIs externas para clasificar
ni para responder.

```
Usuario
  |  mensaje
  v
Frontend (HTML + JS)  --HTTP-->  API (FastAPI)  -->  Nucleo (src/)
                                                      |- nlp/preprocesamiento   limpia el texto
                                                      |- modelo/clasificador    intencion + probabilidad
                                                      |- conocimiento/detector  detecta el tema
                                                      |- dialogo/gestor         contexto + regla -> respuesta
```

Tres piezas colaboran en cada turno:

1. El **clasificador** (TF-IDF de palabras y de caracteres + regresion logistica
   o SVM lineal calibrada) decide *que quiere saber* el usuario: la intencion.
2. El **detector de temas**, basado en un diccionario de sinonimos con
   coincidencia aproximada, decide *de que esta hablando*.
3. El **gestor de dialogo** usa el contexto de la conversacion para resolver
   preguntas de seguimiento como "¿y como funciona?" o "¿y la RAM?".

## Requisitos

- **Python 3.11** (probado con 3.11.15). Las versiones de las dependencias
  estan fijadas con `==` en `requirements.txt` para que el modelo serializado
  cargue sin advertencias.
- Git.
- No se necesita conexion a internet en tiempo de ejecucion: no hay descargas
  de recursos ni llamadas a servicios externos.

## Instalacion

```bash
git clone <url-del-repositorio>
cd ProyectoVic
```

Crear el entorno virtual. Un entorno virtual es una caja aislada con su propio
Python y sus propias bibliotecas, de modo que las versiones de este proyecto no
se mezclan con las de otros:

```bash
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
```

Instalar las dependencias exactas:

```bash
pip install -r requirements.txt
```

Comprobar que quedo bien:

```bash
python -c "import sklearn, pandas, fastapi; print(sklearn.__version__)"
```

## Uso

El repositorio incluye el modelo ya entrenado en `modelos/pipeline.joblib`, asi
que no hace falta reentrenar para usar el chatbot.

```bash
python cli.py                      # chatbot en la consola
python cli.py --debug              # ademas muestra intencion, probabilidades y contexto
```

Para la version web hacen falta dos terminales. En la primera, la API:

```bash
uvicorn api.main:app --reload      # http://127.0.0.1:8000  (documentacion en /docs)
```

En la segunda, el frontend:

```bash
python -m http.server 5500 -d frontend   # http://127.0.0.1:5500
```

## Comandos de desarrollo

| Comando | Para que sirve |
|---|---|
| `python scripts/revisar_dataset.py` | Revisa el dataset: formato, etiquetas, duplicados, casi-duplicados, distribucion por clase y variedad de temas |
| `python scripts/exportar_excel.py` | Genera `data/train.xlsx` para revisar las frases en Excel |
| `python scripts/exportar_excel.py --importar` | Devuelve al CSV los cambios hechos en el Excel |
| `python -m src.modelo.entrenar` | Entrena y compara los dos modelos, elige el mejor y guarda `pipeline.joblib` y `metadata.json` |
| `python -m src.modelo.evaluar` | Evaluacion final sobre `test.csv`. **Se ejecuta una sola vez**, al terminar el proyecto |
| `python scripts/generar_conversaciones.py` | Regenera `docs/conversaciones_ejemplo.md` conversando con el bot real |
| `pytest -q` | Ejecuta las pruebas automaticas (173) |
| `jupyter notebook notebooks/experimentacion.ipynb` | Abre el notebook de experimentacion |

## Regla importante sobre los datos

**Al 3 de diciembre de 2026 `data/test.csv` todavia no existe.** Es lo unico
que bloquea la evaluacion final. Las instrucciones para escribirlo estan en
`docs/instrucciones_test.md`: son 80-96 frases, 1 o 2 horas.

`data/test.csv` lo escribe a mano un integrante que **no vio** `data/train.csv`,
y solo lo leen `src/modelo/evaluar.py` y la ultima celda del notebook. Ninguna
decision del proyecto (hiperparametros, umbral de confianza, stopwords, reglas
de dialogo) se toma mirando los resultados de prueba. Mirarlo antes del final
invalidaria la evaluacion, porque las metricas saldrian infladas.

## Estructura

```
data/            train.csv, test.csv y la base de conocimiento en JSON
src/             nucleo: nlp, conocimiento, modelo, dialogo
modelos/         pipeline.joblib y metadata.json (versionados)
api/             API FastAPI: POST /chat, POST /reiniciar, GET /salud
frontend/        pagina web sin framework
cli.py           cliente de consola
scripts/         revision del dataset, demo del clasificador, evidencia
notebooks/       notebook de experimentacion
docs/            diseno conversacional, decisiones, conversaciones, figuras, evidencia
tests/           pruebas con pytest
```

El nucleo (`src/`) no importa nada de `api/`, `frontend/` ni `cli.py`. La API y
la consola son adaptadores delgados: se puede cambiar la interfaz sin tocar la
logica.

## Estado del proyecto

| Fase | Contenido | Estado |
|---|---|---|
| 0 | Estructura, entorno, `requirements.txt`, `config.py` | Terminada |
| 1 | Diseno conversacional (`docs/diseno_conversacional.md`) | Terminada |
| 2 | `train.csv` (400 frases), script de revision, `DATASET.md` | Terminada |
| 3 | Base de conocimiento JSON (414 respuestas) | Terminada |
| 4 | Entrenamiento del clasificador (`pipeline.joblib`) | Terminada |
| 5 | Gestor de dialogo (9 reglas de contexto) | Terminada |
| 6 | API, frontend y consola | Terminada |
| 7 | Notebook y `evaluar.py` | Codigo listo; **falta `data/test.csv`** |
| 8 | Documentacion final y conversaciones de ejemplo | Terminada |

## El modelo entrenado

`modelos/pipeline.joblib` ya viene en el repositorio: no hay que reentrenar para
usar el chatbot. Lo acompana `modelos/metadata.json`, que dice que modelo es,
con que hiperparametros, que metricas dio y cual es el umbral de confianza.

| | Valor |
|---|---|
| Modelo | SVM lineal calibrada (`CalibratedClassifierCV` sobre `LinearSVC`) |
| F1 macro en validacion cruzada | 0.7381 +/- 0.0316 |
| Accuracy en validacion cruzada | 0.7475 +/- 0.0429 |
| Umbral de confianza tau | 0.30 |
| Margen de ambiguedad | 0.15 |
| Inferencia | 1.98 ms por frase |

Son metricas de **validacion cruzada sobre train**, no la evaluacion final. Esa
ocurre una sola vez en la Fase 7 sobre `data/test.csv`.

Para reentrenar (no hace falta, pero es reproducible: misma semilla, mismos
numeros):

```bash
python -m src.modelo.entrenar                      # entrena, compara y guarda
python scripts/demo_clasificador.py                # clasifica 15 frases nuevas
python scripts/evidencia_entrenamiento.py          # figuras y capturas del reporte
```

Evidencia del entrenamiento, con los numeros explicados:
`docs/evidencia/EVIDENCIA.md`.

## El gestor de dialogo

`src/dialogo/` decide que responde el bot aplicando nueve reglas en orden. La
primera que coincide gana, y la respuesta siempre trae la regla que la produjo,
asi que cada contestacion del bot se puede explicar.

| Regla | Cuando | Que hace |
|---|---|---|
| R1 | el usuario reinicia | borra todo el contexto |
| R2 | habia una aclaracion pendiente y el mensaje la contesta | completa lo que faltaba |
| R3 | el mensaje es solo un tema ("y la RAM?") | hereda la intencion del turno anterior |
| R4 | poca confianza | sin tema: fuera de dominio; con tema: pregunta que quiere saber |
| R5 | dos intenciones empatadas | pregunta cual de las dos |
| R6 | intencion de contenido | usa el tema del mensaje o el del contexto |
| R7 | diferencias | compara dos temas; si falta uno, lo pide |
| R8 | la combinacion tema+intencion no existe | lo dice y ofrece lo que si tiene |
| R9 | saludo, despedida, gracias, capacidades, sobre el bot | responde sin cambiar de tema |

El bot **nunca inventa**: todas las respuestas salen de los JSON de
`data/conocimiento/`. Si no tiene algo, lo dice.

```bash
python scripts/demo_dialogo.py      # cuatro conversaciones con la regla de cada turno
```

## Como usar el chatbot

Hay tres formas, y las tres usan el mismo nucleo.

### 1. Consola (la mas rapida)

```bash
python cli.py --debug
```

Comandos dentro de la conversacion: `/reiniciar`, `/debug`, `/ayuda`, `/salir`.

### 2. Navegador

Hacen falta dos terminales, porque son dos servidores distintos:

```bash
uvicorn api.main:app --reload            # terminal 1: la API, en el puerto 8000
python -m http.server 5500 -d frontend   # terminal 2: la pagina, en el 5500
```

Y se abre http://127.0.0.1:5500 en el navegador. La casilla "Mostrar como
decidio la respuesta" ensena la intencion, las probabilidades y la regla
aplicada en cada turno.

`--reload` reinicia la API al guardar un archivo; es comodo mientras se
desarrolla y no debe usarse en produccion.

### 3. La API directamente

```bash
curl -X POST "http://127.0.0.1:8000/chat?debug=true" \
     -H "Content-Type: application/json" \
     -d '{"sesion_id": "prueba", "mensaje": "¿que es la memoria RAM?"}'
```

| Endpoint | Que hace |
|---|---|
| `POST /chat` | `{"sesion_id", "mensaje"}` -> respuesta del bot; con `?debug=true`, tambien como decidio |
| `POST /reiniciar` | `{"sesion_id"}` -> borra el contexto de esa sesion |
| `GET /salud` | dice si el modelo esta cargado y cual es |

La documentacion interactiva que genera FastAPI sola esta en
http://127.0.0.1:8000/docs.

**Limitacion conocida:** las sesiones viven en un diccionario en memoria. Si el
servidor se reinicia, las conversaciones se pierden, y con varios procesos de
uvicorn cada uno tendria las suyas. Es suficiente para el alcance del proyecto
y esta documentado como tal.

## La evaluacion final (Fase 7)

El cuaderno `notebooks/experimentacion.ipynb` recorre las ocho secciones del
experimento y corre de principio a fin con *Kernel -> Restart & Run All* (unos
11 segundos). Importa las funciones de `src/`, asi que lo que muestra es
exactamente lo que ejecuta el chatbot, y **no sobrescribe** el modelo guardado.

```bash
jupyter notebook notebooks/experimentacion.ipynb
python -m src.modelo.evaluar        # la evaluacion final, por separado
```

### Ejecutar el cuaderno en Google Colab

Colab abre el `.ipynb` solo, sin el resto del proyecto, y el cuaderno importa
`src/`. Hay dos formas de darle los archivos:

```python
# A) desde el repositorio
!git clone <url-del-repositorio> /content/compuguia

# B) desde un zip subido al panel de archivos de Colab
!unzip -q compuguia.zip -d /content/compuguia
```

Despues, instalar las dependencias fijas y ejecutar todo:

```python
!pip install -q -r /content/compuguia/requirements.txt
```

La celda de rutas detecta Colab y busca el proyecto en `/content`; si no lo
encuentra, se detiene con estas mismas instrucciones en pantalla.

`src/modelo/evaluar.py` es el unico modulo que abre `data/test.csv`, una sola
vez. Produce accuracy, precision, recall y F1 macro de los dos modelos, el
reporte por intencion, una matriz de confusion por modelo en `docs/figuras/`, la
lista de errores en `docs/evidencia/errores_test.csv` y el contraste de las
confusiones observadas contra las hipotesis que se escribieron antes de
entrenar.

> **Falta `data/test.csv`.** Lo escribe a mano un integrante del equipo que no
> haya visto `data/train.csv`, siguiendo `docs/instrucciones_test.md` (unas
> 1-2 horas). No se genera por programa a proposito: un conjunto de prueba
> escrito por quien hizo el de entrenamiento mide el parecido entre ambos, no
> lo que el modelo hara con frases nuevas. Sin el no hay metricas finales.

## Documentacion del proyecto

| Archivo | Que contiene |
|---|---|
| `docs/diseno_conversacional.md` | Las 16 intenciones con su significado, los 22 temas y los casos de aclaracion |
| `docs/decisiones.md` | Las 46 decisiones del proyecto, cada una en dos niveles, con las alternativas descartadas |
| `docs/conversaciones_ejemplo.md` | Las seis conversaciones de la especificacion, **generadas ejecutando el bot** |
| `docs/evidencia/EVIDENCIA.md` | Salidas reales del entrenamiento, la clasificacion, el dialogo y las interfaces |
| `docs/instrucciones_test.md` | Como escribir `data/test.csv` sin contaminar la evaluacion |
| `data/DATASET.md` | Procedencia, etiquetas y distribucion de las 400 frases de entrenamiento |
| `data/conocimiento/CONOCIMIENTO.md` | Fuentes de las 414 respuestas de la base de conocimiento |

## Limitaciones conocidas

1. **Falta `data/test.csv`**, asi que no hay metricas finales sobre datos nuevos.
2. **400 frases de entrenamiento para 16 intenciones** son pocas. Las
   intenciones que se confunden entre si son las semanticamente vecinas:
   `definicion` con `utilidad`, `historia` con `funcionamiento`.
3. **Frases con relleno conversacional** ("¿me puedes decir qué es la RAM?")
   pueden irse a `capacidades`, porque el "¿me puedes...?" domina la frase.
4. **Las sesiones de la API viven en memoria** y se pierden al reiniciar el
   servidor.
5. **119 de las 414 respuestas siguen marcadas con `[VERIFICAR]`**: son fechas
   y cifras historicas o de actualidad pendientes de contrastar con fuentes.
6. **El detector de temas es un diccionario cerrado**: un tema que no esta en
   `temas.json` no existe para el bot, aunque el usuario lo nombre bien.
