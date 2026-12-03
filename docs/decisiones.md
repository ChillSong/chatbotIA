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
