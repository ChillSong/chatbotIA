# Cómo escribir `data/test.csv`

**Para quien lo escriba: no abras `data/train.csv` antes de terminar.** Ni lo
mires de reojo. Esta hoja tiene todo lo que necesitas.

Tiempo estimado: 1 a 2 horas. Son 80-96 frases.

---

## 1. Por qué tú y no la computadora

`train.csv` son las preguntas de estudio. `test.csv` es el examen.

Si el examen lo escribe quien ya vio las preguntas de estudio, va a escribir
variantes de lo mismo sin darse cuenta, y la calificación saldrá inflada: el
modelo parecerá mejor de lo que es. Lo mismo pasa si lo genera el mismo modelo
de lenguaje que propuso las frases de entrenamiento.

En términos de la materia, esto es **fuga de datos** (*data leakage*). Es el
error que la rúbrica revisa de forma más directa, y es irreversible: una vez que
viste `train.csv`, ya no puedes escribir un test limpio.

Por eso esta tarea es tuya y no se puede delegar.

---

## 2. Qué escribir

Un archivo `data/test.csv`, en UTF-8, con esta forma exacta:

```csv
texto,intencion
"¿me explicas qué es un procesador?",definicion
"cuántas clases de memoria existen",tipos
```

Reglas del formato:

- La primera línea es exactamente `texto,intencion`. No la cambies.
- El texto va **entre comillas dobles**. Si no lo entrecomillas y la frase
  lleva una coma, el archivo se rompe.
- La etiqueta va **sin comillas** y escrita tal cual aparece en la tabla de
  abajo: minúsculas, con guion bajo, sin acentos.
- Una frase por línea. Sin líneas en blanco al final.

**Escribe 5 o 6 frases por cada una de las 16 intenciones.** Total: entre 80 y
96 frases.

---

## 3. Las 16 intenciones

Escribe el nombre de la etiqueta **exactamente** como está en la columna
izquierda.

| Etiqueta | Qué pide el usuario | Una frase de muestra |
|---|---|---|
| `saludo` | Abre la conversación | "buenas, ¿cómo estás?" |
| `despedida` | Cierra la conversación | "me voy, gracias" |
| `agradecimiento` | Agradece | "qué buena onda, gracias" |
| `definicion` | **Qué es** algo, o **quién fue** alguien | "explícame qué es un servidor" |
| `funcionamiento` | **Cómo** trabaja algo por dentro | "de qué forma lee los datos" |
| `tipos` | **Categorías** o partes de algo | "cuántas clases de memoria existen" |
| `ejemplos` | **Casos concretos** | "menciona dos o tres" |
| `diferencias` | **Comparar dos** conceptos | "qué los hace distintos" |
| `historia` | **Cuándo, quién, cómo surgió** | "en qué época apareció eso" |
| `utilidad` | **Para qué sirve**, por qué importa | "de qué me sirve eso en la práctica" |
| `dato_curioso` | Algo **llamativo** | "échame un dato bueno" |
| `actualidad` | **Qué hay de nuevo**, hacia dónde va | "cómo está eso hoy en día" |
| `capacidades` | **Qué temas** cubre el bot | "qué cosas sabes responder" |
| `sobre_el_bot` | **Qué es** el bot | "tú qué eres exactamente" |
| `reiniciar` | **Borrar** el contexto y empezar | "mejor arranquemos otra vez" |
| `fuera_dominio` | Algo **ajeno** a la computación | "qué me recomiendas de cenar" |

### Las cuatro distinciones que más se confunden

Léelas antes de empezar, porque si etiquetas mal el examen, el resultado no
mide nada.

**`definicion` contra `utilidad`**
*Qué es* contra *para qué sirve*. "¿Qué es una GPU?" es `definicion`.
"¿Para qué sirve una GPU?" es `utilidad`. Si la frase dice *para qué*, *por qué
importa*, *qué ventajas*, es `utilidad`.

**`tipos` contra `ejemplos`**
`tipos` pide **categorías**: "¿qué tipos de software hay?" (respuesta: de
sistema, de aplicación). `ejemplos` pide **instancias concretas**: "dame
ejemplos de software" (respuesta: Word, Chrome). Si la frase dice *tipos*,
*clases*, *categorías*, *cuáles son*, es `tipos`. Si dice *ejemplos*, *como
cuáles*, *menciona*, *nómbrame*, es `ejemplos`.

**`historia` contra `actualidad`**
`historia` mira al pasado ("¿cuándo se inventó?"). `actualidad` mira al
presente y al futuro ("¿cómo va eso ahora?", "¿qué se viene?").

**`capacidades` contra `sobre_el_bot`**
`capacidades` pregunta *qué temas cubres*. `sobre_el_bot` pregunta *qué eres*.
"¿Qué puedes hacer?" es `capacidades`. "¿Eres un robot?" es `sobre_el_bot`.

---

## 4. Los temas de los que puede hablar el bot

Úsalos para variar tus frases. **No escribas las cinco frases de una intención
sobre el mismo tema**: reparte.

- **Fundamentos:** computadora, hardware, software, sistema operativo, bit y
  byte (sistema binario)
- **Componentes:** CPU (procesador), memoria RAM, almacenamiento (disco duro,
  SSD), tarjeta madre, GPU (tarjeta gráfica), periféricos (teclado, mouse,
  monitor, impresora)
- **Historia:** precursores (ábaco, Babbage, Ada Lovelace), Alan Turing, ENIAC,
  generaciones de computadoras, computadora personal, origen de internet
- **Actualidad:** inteligencia artificial, aprendizaje automático (machine
  learning), IA generativa y modelos de lenguaje, computación en la nube,
  computación cuántica

Para `fuera_dominio`, escribe cosas que el bot **no** cubre: precios y
recomendaciones de compra, soporte técnico ("mi laptop no prende"),
programación concreta ("cómo hago un ciclo en Python"), y temas ajenos (clima,
deportes, recetas, salud).

---

## 5. Las seis reglas que hacen útil tu archivo

1. **Escribe como hablarías tú, no como escribirías un examen.** Si todas tus
   frases son gramaticalmente perfectas, el examen es más fácil que el uso
   real y no mide nada.

2. **Varía el registro.** Unas formales ("¿podrías explicarme...?"), unas
   informales ("oye y eso cómo va"), unas telegráficas ("ejemplos"), unas sin
   signos ni acentos ("como funciona la ram"), y **dos o tres con erratas
   reales** ("komo", "grasias", "difrencia"). Escribe las erratas que de
   verdad cometes al teclear rápido.

3. **Reparte los temas.** Si tus seis frases de `historia` hablan todas del
   ENIAC, no estás midiendo si el modelo entiende "historia": estás midiendo si
   reconoce la palabra ENIAC.

4. **Incluye frases sin tema.** Por lo menos una o dos por intención de
   contenido: "¿y eso qué es?", "¿cómo funciona?", "¿por ejemplo?", "¿y quién
   lo inventó?". Son las más difíciles y las más parecidas al uso real, porque
   dependen del contexto de la conversación.

5. **Varía el largo.** Frases de una palabra y frases de quince.

6. **No te esfuerces en que el bot acierte.** Tu trabajo no es escribir
   preguntas fáciles. Es escribir preguntas **representativas**. Si el modelo
   falla en varias, eso es información valiosa para el análisis de errores del
   reporte, no un problema.

### Lo que NO debes hacer

- No abras `train.csv` "nada más para ver el formato". El formato completo está
  en §2.
- No le pidas las frases a ChatGPT, Claude ni a ningún otro modelo. Invalida el
  conjunto por la misma razón que invalidaría mirar `train.csv`.
- No pidas que nadie te las revise si esa persona trabajó en `train.csv`.
- No corrijas el archivo después de ver los resultados del modelo. En cuanto
  ajustas el test para que el modelo salga mejor, el test deja de ser un test.

---

## 6. Cuando termines

1. Guarda el archivo como `data/test.csv`, en UTF-8.
2. Avisa al equipo que ya está. **No lo edites después.**
3. El equipo comprueba el formato con este comando, que cuenta las frases por
   intención **sin mostrar el contenido**:

   ```bash
   python -c "import pandas as pd; d=pd.read_csv('data/test.csv'); print(len(d),'frases'); print(d.intencion.value_counts().to_string())"
   ```

4. La evaluación final (`python -m src.modelo.evaluar`) se ejecuta **una sola
   vez**, cuando el modelo y el gestor ya están terminados. Lo que salga, sale,
   y se analiza tal cual en el reporte.

---

## 7. Plantilla para copiar

Copia esto en tu editor de texto y rellénalo. Las líneas que empiezan con `#`
son recordatorios: **bórralas antes de guardar**, porque el CSV no admite
comentarios.

```csv
texto,intencion
# saludo (5 o 6)
"",saludo
"",saludo
"",saludo
"",saludo
"",saludo
# despedida
"",despedida
"",despedida
"",despedida
"",despedida
"",despedida
# agradecimiento
"",agradecimiento
"",agradecimiento
"",agradecimiento
"",agradecimiento
"",agradecimiento
# definicion  (reparte temas: uno de fundamentos, uno de componentes, uno de historia, uno de actualidad...)
"",definicion
"",definicion
"",definicion
"",definicion
"",definicion
"",definicion
# funcionamiento  (incluye una sin tema: "¿y cómo funciona?")
"",funcionamiento
"",funcionamiento
"",funcionamiento
"",funcionamiento
"",funcionamiento
"",funcionamiento
# tipos  (categorías, NO ejemplos concretos)
"",tipos
"",tipos
"",tipos
"",tipos
"",tipos
# ejemplos  (instancias concretas; incluye una sin tema: "¿por ejemplo?")
"",ejemplos
"",ejemplos
"",ejemplos
"",ejemplos
"",ejemplos
# diferencias  (algunas con dos temas, alguna sin ninguno: "¿en qué se diferencian?")
"",diferencias
"",diferencias
"",diferencias
"",diferencias
"",diferencias
# historia  (pasado; incluye una sin tema: "¿y quién lo inventó?")
"",historia
"",historia
"",historia
"",historia
"",historia
# utilidad  (para qué sirve / por qué importa)
"",utilidad
"",utilidad
"",utilidad
"",utilidad
"",utilidad
# dato_curioso
"",dato_curioso
"",dato_curioso
"",dato_curioso
"",dato_curioso
"",dato_curioso
# actualidad  (presente y futuro)
"",actualidad
"",actualidad
"",actualidad
"",actualidad
"",actualidad
# capacidades  (qué temas cubres)
"",capacidades
"",capacidades
"",capacidades
"",capacidades
"",capacidades
# sobre_el_bot  (qué eres)
"",sobre_el_bot
"",sobre_el_bot
"",sobre_el_bot
"",sobre_el_bot
"",sobre_el_bot
# reiniciar
"",reiniciar
"",reiniciar
"",reiniciar
"",reiniciar
"",reiniciar
# fuera_dominio  (precios, soporte técnico, programación, temas ajenos)
"",fuera_dominio
"",fuera_dominio
"",fuera_dominio
"",fuera_dominio
"",fuera_dominio
```
