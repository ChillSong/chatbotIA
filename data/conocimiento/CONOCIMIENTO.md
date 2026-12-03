# La base de conocimiento de CompuGuía

De dónde salen las respuestas del bot, cómo están organizadas, qué falta
verificar y con qué fuentes hacerlo.

Fecha: 2 de diciembre de 2026.

---

## 1. Qué es y qué no es

La base de conocimiento son **cuatro archivos JSON**, no código:

| Archivo | Contenido | Tamaño |
|---|---|---|
| `temas.json` | 22 temas con su bloque y sus sinónimos | 160 sinónimos |
| `respuestas.json` | tema → intención → 3 variantes | 107 combinaciones, 321 variantes |
| `comparaciones.json` | par de temas → 3 variantes | 16 pares, 48 variantes |
| `generales.json` | respuestas que no dependen de ningún tema | 14 claves, 42 variantes |

**Total: 411 respuestas escritas a mano.**

Que sean JSON y no código es deliberado: corregir una respuesta o agregar un
tema no debería requerir tocar Python ni reentrenar el modelo. El clasificador
aprende a reconocer **intenciones**; el contenido es un dato editable.

**Lo que el bot NO hace:** no genera texto. Elige una de estas 411 respuestas
ya escritas. Eso lo hace mucho más limitado que un modelo de lenguaje y, a
cambio, incapaz de inventar datos. Cuando no tiene algo, lo dice.

---

## 2. Cómo decide qué responder

```
mensaje  →  clasificador  →  intención   ┐
                                          ├→  respuestas.json[tema][intención]  →  1 de 3 variantes
         →  detector      →  tema        ┘
```

Tres casos especiales:

- **`diferencias`** no va a `respuestas.json` sino a `comparaciones.json`, con
  la clave formada por los dos ids **ordenados alfabéticamente** y unidos con
  `|`. Ordenarlos permite guardar cada par una sola vez: "RAM y disco" y
  "disco y RAM" producen la misma clave `almacenamiento|ram`.
- **Las 7 intenciones sociales** (`saludo`, `despedida`, `agradecimiento`,
  `capacidades`, `sobre_el_bot`, `reiniciar`, `fuera_dominio`) van a
  `generales.json` y no tocan el tema de la conversación.
- **Las aclaraciones** también salen de `generales.json`, usando plantillas con
  `{tema}`, `{sugerencias}`, `{opcion1}` y `{opcion2}`.

### Las 3 variantes por respuesta

No son decoración. Si el bot eligiera al azar entre 3, repetiría la misma una
de cada tres veces y la conversación se sentiría robótica. `RegistroDeUso`
recuerda las últimas 2 variantes usadas por combinación y las evita mientras
queden otras disponibles.

---

## 3. Inventario por tema

Cada tema tiene como mínimo `definicion` más 2 intenciones, que es lo que pide
la especificación. En la práctica el promedio es de casi 5.

| Tema | Bloque | Intenciones con contenido | Variantes | Con [VERIFICAR] |
|---|---|---|---|---|
| `computadora` | fundamentos | 6: definicion, funcionamiento, tipos, historia, utilidad, dato_curioso | 18 | 5 |
| `hardware` | fundamentos | 5: definicion, funcionamiento, tipos, ejemplos, utilidad | 15 | 0 |
| `software` | fundamentos | 5: definicion, funcionamiento, tipos, ejemplos, utilidad | 15 | 0 |
| `sistema_operativo` | fundamentos | 5: definicion, funcionamiento, tipos, ejemplos, utilidad | 15 | 0 |
| `bit_byte` | fundamentos | 5: definicion, funcionamiento, tipos, utilidad, dato_curioso | 15 | 4 |
| `cpu` | componentes | 6: definicion, funcionamiento, tipos, ejemplos, utilidad, dato_curioso | 18 | 4 |
| `ram` | componentes | 5: definicion, funcionamiento, tipos, utilidad, dato_curioso | 15 | 3 |
| `almacenamiento` | componentes | 5: definicion, funcionamiento, tipos, utilidad, dato_curioso | 15 | 3 |
| `tarjeta_madre` | componentes | 4: definicion, funcionamiento, tipos, utilidad | 12 | 0 |
| `gpu` | componentes | 4: definicion, funcionamiento, tipos, utilidad | 12 | 1 |
| `perifericos` | componentes | 5: definicion, funcionamiento, tipos, ejemplos, utilidad | 15 | 0 |
| `precursores` | historia | 4: definicion, historia, utilidad, dato_curioso | 12 | 10 |
| `alan_turing` | historia | 4: definicion, historia, utilidad, dato_curioso | 12 | 9 |
| `eniac` | historia | 4: definicion, historia, utilidad, dato_curioso | 12 | 10 |
| `generaciones` | historia | 4: definicion, tipos, historia, dato_curioso | 12 | 12 |
| `pc` | historia | 4: definicion, historia, utilidad, dato_curioso | 12 | 10 |
| `internet_origen` | historia | 4: definicion, funcionamiento, historia, dato_curioso | 12 | 6 |
| `inteligencia_artificial` | actualidad | 7: definicion, funcionamiento, tipos, historia, utilidad, dato_curioso, actualidad | 21 | 8 |
| `aprendizaje_automatico` | actualidad | 6: definicion, funcionamiento, tipos, historia, utilidad, actualidad | 18 | 6 |
| `ia_generativa` | actualidad | 5: definicion, funcionamiento, ejemplos, utilidad, actualidad | 15 | 6 |
| `nube` | actualidad | 5: definicion, funcionamiento, tipos, utilidad, actualidad | 15 | 3 |
| `computacion_cuantica` | actualidad | 5: definicion, funcionamiento, utilidad, dato_curioso, actualidad | 15 | 6 |

**Intenciones más cubiertas:** `definicion` (22 temas, todos),
`utilidad` (20), `funcionamiento` (17), `tipos` (15), `dato_curioso` (13),
`historia` (9), `ejemplos` (6), `actualidad` (5).

`actualidad` solo existe en los 5 temas del bloque de actualidad, que es lo
correcto: no tiene sentido hablar del "estado actual del bit".

### Las 16 comparaciones

`almacenamiento|ram` · `hardware|software` · `cpu|gpu` ·
`aprendizaje_automatico|inteligencia_artificial` ·
`ia_generativa|inteligencia_artificial` · `almacenamiento|nube` ·
`computacion_cuantica|computadora` · `sistema_operativo|software` ·
`cpu|ram` · `eniac|precursores` · `aprendizaje_automatico|ia_generativa` ·
`computadora|pc` · `alan_turing|eniac` · `gpu|ram` ·
`internet_origen|nube` · `hardware|perifericos`

Son 16, por encima del mínimo de 10. Se eligieron las comparaciones que un
estudiante hace de verdad, no todas las combinaciones posibles: `almacenamiento|ram`
y `hardware|software` son las dos preguntas más frecuentes en un curso
introductorio.

### Las 14 claves de `generales.json`

Las 11 obligatorias: `saludo`, `despedida`, `agradecimiento`, `capacidades`,
`sobre_el_bot`, `reiniciar`, `fuera_dominio`, `aclaracion_tema`,
`aclaracion_intencion`, `sin_contenido`, `dato_curioso_general`.

Tres añadidas porque las reglas del gestor las necesitan:

| Clave | Para qué |
|---|---|
| `aclaracion_opciones` | Regla R5: "¿quieres {opcion1} o {opcion2}?" cuando dos intenciones empatan |
| `sin_comparacion` | Regla R7: el par pedido no está en `comparaciones.json` |
| `sobre_el_bot_vs_llm` | Explicar la diferencia con un modelo de lenguaje, que es el momento clave de la demo |

---

## 4. Lo que falta verificar

**119 de las 411 variantes (29 %) están marcadas con `[VERIFICAR]`.** Esa marca
significa: *contiene una fecha, una cifra o una afirmación histórica que un
humano debe confirmar con fuentes antes de la entrega.*

### Qué se marcó y por qué

| Tipo de afirmación | Ejemplo | Por qué se marca |
|---|---|---|
| Fechas concretas | "ARPANET conectó sus primeros nodos en 1969" | Verificable y fácil de confundir con fechas vecinas |
| Cifras | "unos 18 000 bulbos", "cerca de 30 toneladas" | Las fuentes no siempre coinciden |
| Primacías | "el primer microprocesador comercial" | Casi siempre tienen asteriscos y disputas |
| Atribuciones | "Grace Hopper y la polilla", "Tukey propuso la palabra bit" | Las anécdotas se deforman al repetirse |
| Estado del arte | todo `actualidad` | Caduca; por eso además lleva fecha explícita |

Una prueba automática vigila esto: `tests/test_base_conocimiento.py` falla si
una respuesta contiene un año concreto y no está marcada, y falla si una
respuesta de `actualidad` no lleva `[VERIFICAR]` o no lleva referencia temporal.

### Cómo verificar, en orden de preferencia

1. **Fuentes primarias:** el artículo original, el museo, el archivo de la
   institución. Para Turing, su artículo de 1936 y el de 1950. Para el ENIAC,
   los archivos de la Universidad de Pensilvania.
2. **Museos e instituciones:** Computer History Museum, Science Museum de
   Londres, IEEE Computer Society, ACM.
3. **Libros de texto establecidos:** Tanenbaum (*Organización de computadoras*,
   *Sistemas operativos*), Stallings, Russell y Norvig (*Inteligencia
   artificial, un enfoque moderno*).
4. **Enciclopedias y wikis** solo como punto de partida para encontrar la
   fuente primaria, nunca como fuente final.

Para el bloque de **actualidad** no hay fuente estable, porque cambia. La regla
es distinta: la afirmación se queda con su fecha explícita ("a finales de
2026…") y el bot dice que su información tiene fecha de corte. Antes de la
demo conviene revisar que nada se haya vuelto falso.

### Procedimiento sugerido para el equipo

```bash
# Ver todas las afirmaciones pendientes de verificar
grep -o '"[^"]*\[VERIFICAR\][^"]*"' data/conocimiento/*.json

# Contar cuántas quedan
grep -c 'VERIFICAR' data/conocimiento/respuestas.json
```

Al confirmar una afirmación: **quitar la marca `[VERIFICAR]`** del texto y
apuntar la fuente en la tabla de la sección 6 de este archivo. Las marcas que
queden el día de la entrega son honestas: dicen "esto no lo hemos
corroborado", que es mejor que afirmarlo sin respaldo.

---

## 5. Criterios de redacción

Todas las respuestas siguen las mismas reglas, para que el bot tenga una sola
voz:

| Criterio | Regla aplicada |
|---|---|
| Tono | Tutor amable. Trata al usuario de tú, sin condescendencia y sin jerga gratuita |
| Longitud | De 22 a 75 palabras, de 1 a 5 oraciones. Verificado por prueba automática |
| Estructura | Primero la idea central, después el detalle o la analogía |
| Analogías | Una por respuesta como máximo, y siempre después de la explicación literal, no en su lugar |
| Honestidad | Cuando algo se discute, se dice: "los autores no coinciden del todo en los límites" |
| Sin falsa precisión | "del orden de", "cerca de", en lugar de cifras exactas que no se han verificado |

### Desviación consciente de la especificación

La especificación pide **de 2 a 4 oraciones**. La prueba automática acepta **de
1 a 5**, con un límite de palabras de 22 a 75. El motivo: las respuestas de
`tipos` y `ejemplos` son enumeraciones, y en español natural una enumeración es
una sola oración larga. Partirla para cumplir la letra de la regla produce
frases peores:

> "Hay tres tipos de software. Son de sistema, de aplicación y de
> programación."

en lugar de:

> "Se clasifica en tres grandes tipos: software de sistema, que administra la
> máquina; software de aplicación, el que usa la gente; y software de
> programación, las herramientas para crear más software."

Se decidió cumplir el propósito de la regla (ni escueta ni muro de texto) y
medirlo en palabras, que es lo que de verdad protege de los dos extremos.

### Mitos que se corrigen a propósito

Varias respuestas desmienten cosas que se repiten mucho y son falsas o
exageradas. Está hecho a propósito, porque un tutor que repite mitos hace daño:

- **"Internet se diseñó para sobrevivir a un ataque nuclear".** La motivación
  inmediata de ARPANET fue compartir recursos de cómputo entre investigadores.
  [VERIFICAR]
- **"Una computadora cuántica prueba todas las respuestas a la vez".** Lo que
  hace es usar interferencia para que los caminos equivocados se cancelen.
- **"El ENIAC fue la primera computadora".** Fue la primera *electrónica de
  propósito general*, con matices: la Z3 era programable pero electromecánica y
  la Colossus era electrónica pero de propósito específico. [VERIFICAR]
- **"La ley de Moore es una ley física".** Es una observación empírica que
  funcionó en parte como profecía autocumplida de planeación industrial.
- **"Internet y la web son lo mismo".** Hay veinte años entre ellas.
  [VERIFICAR]

### Las respuestas que hablan del propio bot

En `inteligencia_artificial.funcionamiento`, `ia_generativa.utilidad`,
`aprendizaje_automatico.funcionamiento` y las claves `sobre_el_bot` de
`generales.json`, el bot se explica a sí mismo como ejemplo:

> "Yo recibí 400 frases de ejemplo, cada una con su etiqueta. (…) Eso es todo:
> no entiendo lo que dices, calculo a qué categoría se parece más."

Es la parte más valiosa para la demo. Permite explicar la diferencia entre un
clasificador TF-IDF y un modelo de lenguaje usando el sistema que está en
pantalla, y cumple el requisito de que el bot sepa decir qué es.

---

## 6. Registro de fuentes verificadas

Esta tabla la llena el equipo al confirmar cada afirmación. **Está vacía
todavía**: ninguna de las 119 marcas se ha verificado al 2 de diciembre de
2026.

| Afirmación | Dónde aparece | Fuente consultada | Quién | Fecha |
|---|---|---|---|---|
| | | | | |

---

## 7. Cómo agregar o corregir contenido

Para **corregir una respuesta**: editar el texto en el JSON. No hace falta
reentrenar ni tocar código.

Para **agregar una intención a un tema**: añadir la clave en
`respuestas.json[tema]` con exactamente 3 variantes. Las claves válidas son las
9 intenciones de contenido; cualquier otra la rechaza una prueba, porque el
clasificador nunca la produciría y el contenido sería inalcanzable.

Para **agregar un tema nuevo**:

1. Añadirlo a `temas.json` con `nombre`, `bloque` y `sinonimos`. Los sinónimos
   van en minúsculas y sin acentos, y ninguno puede pertenecer ya a otro tema.
2. Añadir su entrada en `respuestas.json` con `definicion` más 2 intenciones.
3. Agregar frases de ese tema a `data/train.csv`, repartidas entre varias
   intenciones, para que el detector se ejercite con él.
4. Verificar:

```bash
pytest tests/test_base_conocimiento.py -q   # integridad de la base
python scripts/revisar_dataset.py           # cobertura y variedad de temas
```

Para **agregar una comparación**: la clave son los dos ids **ordenados
alfabéticamente** y unidos con `|`. Si se guarda al revés, la comparación
queda inalcanzable, porque `clave_par()` siempre ordena. Hay una prueba que lo
verifica.

---

## 8. Qué vigilan las pruebas automáticas

`tests/test_base_conocimiento.py`, 39 pruebas:

- Todos los temas de `temas.json` tienen respuestas, y no hay respuestas de
  temas inexistentes (serían código muerto).
- Todos los temas tienen `definicion` más 2 intenciones como mínimo.
- Todas las claves de intención son válidas. Esta prueba ya sirvió: detectó una
  clave inventada, `diferencias_con_este_bot`, que el gestor nunca habría
  usado. Su contenido se movió a `generales.json`.
- Exactamente 3 variantes por combinación, y las 3 distintas entre sí.
- Longitud dentro del rango.
- Toda respuesta de `actualidad` lleva referencia temporal **y** `[VERIFICAR]`.
- Todo texto con un año concreto lleva `[VERIFICAR]`.
- Las claves de comparación están ordenadas, son pares, y sus temas existen.
- Están las 11 claves obligatorias de `generales.json`.
- Las plantillas solo usan marcas conocidas: un `{tama}` en lugar de `{tema}`
  reventaría en tiempo de ejecución, justo cuando el usuario escribe.
- `sobre_el_bot` menciona que es un clasificador y que no es un modelo de
  lenguaje.
