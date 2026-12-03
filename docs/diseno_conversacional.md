# Diseño conversacional de CompuGuía

Fase 1. Este documento define **qué significa cada intención**, **qué temas
existen** y **cómo se comporta el bot** en los casos difíciles. Es el contrato
que siguen después el dataset (Fase 2), la base de conocimiento (Fase 3) y el
gestor de diálogo (Fase 5).

Fecha: 2 de diciembre de 2026.

---

## 1. La idea central: intención y tema son independientes

El bot separa dos preguntas distintas sobre cada mensaje:

| Pregunta | Quién la responde | Resultado |
|---|---|---|
| ¿**Qué** quiere saber el usuario? | El clasificador entrenado (TF-IDF + modelo lineal) | Una de 16 intenciones |
| ¿**De qué** está hablando? | El detector de temas (diccionario de sinónimos) | 0, 1 o 2 temas |

"¿Qué es la RAM?" y "¿Qué es la inteligencia artificial?" son **la misma
intención** (`definicion`) con temas distintos. Esta separación es la decisión
de diseño más importante del proyecto: con 16 intenciones y 22 temas se cubren
hasta 352 combinaciones sin tener que entrenar 352 clases.

**Consecuencia para el dataset:** las frases de una intención deben repartirse
entre muchos temas. Si todas las frases de `historia` hablaran de ENIAC, el
modelo aprendería el atajo falso "ENIAC = historia" y fallaría con
"¿quién inventó el mouse?".

---

## 2. Los 22 temas

Cada tema tiene un `id` (lo que usa el código), un nombre legible y sinónimos
que el detector reconoce.

### Bloque: fundamentos

| id | Nombre | Sinónimos principales |
|---|---|---|
| `computadora` | computadora | computadora, computador, ordenador, pc, máquina, equipo de cómputo |
| `hardware` | hardware | hardware, parte física, componentes físicos, lo físico |
| `software` | software | software, programas, aplicaciones, apps, parte lógica |
| `sistema_operativo` | sistema operativo | sistema operativo, so, windows, linux, macos, android |
| `bit_byte` | bit y byte | bit, byte, bits, bytes, sistema binario, binario, código binario |

### Bloque: componentes

| id | Nombre | Sinónimos principales |
|---|---|---|
| `cpu` | CPU | cpu, procesador, micro, microprocesador, unidad central de procesamiento |
| `ram` | memoria RAM | ram, memoria ram, memoria, memoria principal, memoria de acceso aleatorio |
| `almacenamiento` | almacenamiento | disco duro, disco, hdd, ssd, almacenamiento, memoria secundaria |
| `tarjeta_madre` | tarjeta madre | tarjeta madre, placa madre, motherboard, board, placa base |
| `gpu` | GPU | gpu, tarjeta gráfica, tarjeta de video, gráfica, procesador gráfico |
| `perifericos` | periféricos | periféricos, periférico, teclado, mouse, ratón, impresora, monitor, dispositivos de entrada, dispositivos de salida |

### Bloque: historia

| id | Nombre | Sinónimos principales |
|---|---|---|
| `precursores` | precursores de la computación | ábaco, pascalina, babbage, charles babbage, ada lovelace, máquina analítica, telar de jacquard |
| `alan_turing` | Alan Turing | turing, alan turing, máquina de turing, prueba de turing, test de turing |
| `eniac` | ENIAC | eniac, primera computadora electrónica, eckert, mauchly |
| `generaciones` | generaciones de computadoras | generaciones, generación de computadoras, bulbos, válvulas, transistores, circuitos integrados |
| `pc` | computadora personal | computadora personal, pc de escritorio, altair, apple ii, ibm pc, microcomputadora |
| `internet_origen` | origen de internet | internet, arpanet, origen de internet, www, web, red de redes |

### Bloque: actualidad

| id | Nombre | Sinónimos principales |
|---|---|---|
| `inteligencia_artificial` | inteligencia artificial | ia, inteligencia artificial, ai |
| `aprendizaje_automatico` | aprendizaje automático | aprendizaje automático, machine learning, ml, aprendizaje de máquina, redes neuronales |
| `ia_generativa` | IA generativa y LLM | ia generativa, llm, modelo de lenguaje, modelos de lenguaje, chatgpt, gemini, claude, gpt |
| `nube` | computación en la nube | nube, cloud, computación en la nube, servicios en la nube, servidores remotos |
| `computacion_cuantica` | computación cuántica | cuántica, computación cuántica, computadora cuántica, qubit, qubits |

### Mínimo aceptable si falta tiempo

Si hay que recortar, se eliminan **en este orden**: `tarjeta_madre`, `pc`,
`internet_origen`, `nube`. Quedan 18 temas y los cuatro bloques siguen
representados.

> Nota: el plan original habla de "20 temas", pero la lista de
> identificadores de la especificacion contiene 22. Se respeta la lista de
> identificadores, que es la que usa el codigo.

### Fuera del dominio

Se responde con `fuera_dominio`, explicando el límite y redirigiendo:

- Soporte técnico: "mi laptop no prende", "se me borró un archivo".
- Programación concreta: "¿cómo hago un ciclo for en Python?".
- Compras, precios, marcas: "¿qué laptop me recomiendas?".
- Noticias en tiempo real: el bot no consulta internet.
- Cualquier cosa ajena a la computación: clima, deportes, recetas, salud.

---

## 3. Las 16 intenciones

Cada ficha trae: qué pide el usuario, con qué se confunde y **cómo se
distingue**, ejemplos que sí son de la clase y ejemplos que no.

---

### 3.1 `saludo`

Abrir la conversación. No pide información.

- **Sí:** "hola", "buenas tardes", "qué onda", "hey", "buenos días, ¿me ayudas?"
- **No:** "hola, ¿qué es la RAM?" → esa es `definicion`. Si el mensaje trae una
  pregunta real, la pregunta gana; el saludo es solo cortesía.
- **Respuesta:** saluda y menciona los cuatro bloques que cubre.
- **Efecto en el contexto:** ninguno. No cambia `tema_actual`.

### 3.2 `despedida`

Cerrar la conversación.

- **Sí:** "adiós", "nos vemos", "ya me voy", "hasta luego", "bye"
- **No:** "gracias" solo → `agradecimiento`. Suelen ir juntos ("gracias, adiós");
  si hay despedida explícita, gana `despedida`.
- **Respuesta:** se despide e invita a volver.

### 3.3 `agradecimiento`

Agradecer. No pide información nueva.

- **Sí:** "gracias", "muchas gracias", "me sirvió mucho", "excelente, gracias"
- **No:** "gracias, ¿y la CPU?" → la pregunta manda.
- **Respuesta:** responde brevemente y ofrece seguir.

### 3.4 `definicion`

**Qué es** algo, o **quién fue** alguien. La intención más frecuente.

- **Sí:** "¿qué es el hardware?", "¿quién fue Turing?", "defíneme la nube",
  "explícame qué es un byte", "a qué se refiere el machine learning"
- **Frontera con `utilidad`:** `definicion` responde *qué es*; `utilidad`
  responde *para qué sirve*. "¿Qué es la GPU?" vs "¿para qué sirve la GPU?".
  Si el usuario pregunta ambas cosas en una ("qué es y para qué sirve"), se
  prefiere `definicion`, porque la respuesta de definición ya la ubica.
- **Frontera con `funcionamiento`:** *qué es* vs *cómo trabaja por dentro*.
- **No:** "¿cómo funciona la RAM?" → `funcionamiento`.

### 3.5 `funcionamiento`

**Cómo funciona** o **cómo hace** lo que hace. Pide el mecanismo.

- **Sí:** "¿cómo funciona un procesador?", "¿cómo trabaja la RAM?",
  "¿de qué manera procesa los datos?", "cómo opera un sistema operativo",
  "cómo le hace para aprender"
- **Frontera con `definicion`:** la palabra clave es *cómo*. "¿Qué es la
  memoria caché?" es definición; "¿cómo usa la caché el procesador?" es
  funcionamiento.
- **Cuidado:** "¿cómo funcionas tú?" es `sobre_el_bot`, no `funcionamiento`.
  El tema es el bot, no un tema del dominio.

### 3.6 `tipos`

**Clasificaciones o partes** de algo. Pide una lista de categorías.

- **Sí:** "¿qué tipos de software hay?", "¿cuáles son las generaciones?",
  "¿qué clases de memoria existen?", "¿en cuántas partes se divide el
  hardware?", "qué variedades hay"
- **Frontera con `ejemplos`** (la confusión más esperada): `tipos` pide
  **categorías** ("software de sistema, de aplicación, de programación");
  `ejemplos` pide **instancias concretas** ("Word, Chrome, Photoshop"). Señal
  léxica: *tipos, clases, categorías, cuáles son, se divide* → `tipos`;
  *ejemplos, como cuáles, dame algunos, menciona* → `ejemplos`.
- **No:** "dame ejemplos de software" → `ejemplos`.

### 3.7 `ejemplos`

**Casos concretos**.

- **Sí:** "dame ejemplos de periféricos", "¿por ejemplo?", "¿como cuáles?",
  "menciona algunos", "nómbrame tres"
- Puede venir **sin tema**: "¿por ejemplo?" se resuelve con `tema_actual`.
- **No:** "¿qué tipos de periféricos hay?" → `tipos`.

### 3.8 `diferencias`

**Comparar dos conceptos.**

- **Sí:** "¿diferencia entre RAM y disco duro?", "¿en qué se distinguen?",
  "¿qué es mejor, HDD o SSD?", "no entiendo cuál es la diferencia",
  "¿hardware y software son lo mismo?"
- Es la única intención que necesita **dos** temas. El gestor los completa con
  el contexto (regla R7).
- **No:** "¿qué es un SSD?" → `definicion`, aunque mencione un solo término de
  un par comparable.

### 3.9 `historia`

**Cuándo, quién o cómo surgió** algo. Pasado.

- **Sí:** "¿cuándo se inventó?", "¿quién creó la primera computadora?",
  "¿cómo nació internet?", "¿en qué año salió?", "cuál es el origen"
- **Frontera con `definicion`:** "¿quién fue Alan Turing?" es `definicion`
  (pide la ficha de la persona). "¿Quién inventó el transistor?" es `historia`
  (pide el hecho histórico sobre otra cosa). Regla práctica: si el tema **es**
  una persona o un hito histórico, *quién fue* es definición; si el tema es un
  objeto, *quién lo hizo* es historia.
- **Frontera con `actualidad`:** `historia` mira al pasado, `actualidad` al
  presente y al futuro. "¿Cómo ha evolucionado la IA?" es ambigua a propósito y
  es uno de los casos de aclaración (ver §5).
- **Frontera con `dato_curioso`:** `historia` pide el hecho principal;
  `dato_curioso` pide algo llamativo o anecdótico.

### 3.10 `utilidad`

**Para qué sirve** o **por qué importa**.

- **Sí:** "¿para qué sirve la GPU?", "¿por qué es importante el sistema
  operativo?", "¿de qué me sirve saber binario?", "qué ventajas tiene",
  "para qué se usa"
- **Frontera con `definicion`:** ver §3.4.
- **Frontera con `ejemplos`:** "¿para qué se usa?" pide la función;
  "¿dónde se usa?" con respuesta de lista puede caer en `ejemplos`. Si pide
  usos concretos enumerables, es `ejemplos`.

### 3.11 `dato_curioso`

Un dato **llamativo**.

- **Sí:** "cuéntame algo curioso", "¿un dato interesante de ENIAC?",
  "dime algo que no sepa", "algo sorprendente", "sabías que..."
- Sin tema ni contexto usa `dato_curioso_general`.
- **Frontera con `historia`:** ver §3.9.

### 3.12 `actualidad`

**Qué hay de nuevo** o **hacia dónde va**. Presente y futuro.

- **Sí:** "¿qué hay de nuevo en IA?", "¿cuál es el futuro de la computación
  cuántica?", "¿cómo va eso ahora?", "qué tan avanzado está", "qué se espera
  en los próximos años"
- **Respuestas fechadas.** Toda respuesta de `actualidad` incluye la referencia
  temporal ("a finales de 2026...") y queda marcada con `[VERIFICAR]` hasta que
  un humano la revise con fuentes. El bot no consulta internet; su información
  tiene fecha de corte y debe decirlo.
- **Frontera con `historia`:** ver §3.9.

### 3.13 `capacidades`

**Qué puede responder el bot.** Pregunta por el alcance, no por el bot en sí.

- **Sí:** "¿qué sabes?", "¿en qué me ayudas?", "ayuda", "¿de qué temas puedes
  hablar?", "qué puedo preguntarte"
- **Frontera con `sobre_el_bot`:** `capacidades` pregunta *qué temas cubres*;
  `sobre_el_bot` pregunta *qué eres*. "¿Qué puedes hacer?" → `capacidades`.
  "¿Eres una IA?" → `sobre_el_bot`.
- **Respuesta:** lista los cuatro bloques y ejemplos de preguntas.

### 3.14 `sobre_el_bot`

**Qué es o cómo funciona el bot.**

- **Sí:** "¿eres una IA?", "¿cómo funcionas?", "¿eres ChatGPT?", "¿quién te
  hizo?", "¿eres un robot?", "qué modelo usas"
- **Respuesta:** explica que es un clasificador de intenciones entrenado por
  estudiantes sobre TF-IDF, que elige respuestas de una base escrita a mano, y
  que **no** es un modelo de lenguaje: no genera texto nuevo ni consulta
  internet.
- Esta intención es la joya de la demo: permite explicar la diferencia entre el
  clasificador del proyecto y un LLM.

### 3.15 `reiniciar`

**Borrar el contexto** y empezar de nuevo.

- **Sí:** "empecemos de nuevo", "olvida lo anterior", "reinicia", "borra todo",
  "cambiemos de tema", "desde cero"
- **Efecto:** limpia `tema_actual`, `tema_anterior`, `ultima_intencion`,
  `aclaracion_pendiente` e `historial`. Es la regla R1, la de mayor prioridad:
  se aplica incluso si hay una aclaración pendiente.
- **No:** "hablemos de la GPU" no es reinicio; es `definicion` con tema nuevo.

### 3.16 `fuera_dominio`

Algo **ajeno al dominio**.

- **Sí:** "¿quién ganó el partido?", "receta de pozole", "mi laptop no prende",
  "¿cómo hago un for en Python?", "¿qué laptop me recomiendas?", "cuánto cuesta
  un procesador", "qué clima va a hacer"
- **Respuesta:** explica el límite con amabilidad y redirige a lo que sí puede.
- **Doble mecanismo.** Esta clase entrenada **y** el umbral de confianza se
  combinan a propósito:
  - La clase atrapa los casos *típicos* de fuera de dominio, parecidos a los
    que vio en entrenamiento.
  - El umbral atrapa los casos *raros*, que no se parecen a nada: un
    clasificador de 16 clases siempre devuelve una de las 16, por confiado que
    sea el error. Si `max P(intención|x) < τ`, el bot pregunta en vez de
    adivinar.

  Ninguno de los dos basta solo: sin la clase, toda pregunta rara pediría
  aclaración en lugar de explicar el límite; sin el umbral, una frase
  disparatada recibiría una respuesta segura y equivocada.

---

## 4. Uso del contexto: las 9 reglas

El estado de la conversación (`EstadoConversacion`) guarda `tema_actual`,
`tema_anterior`, `ultima_intencion`, `aclaracion_pendiente`, `historial` y
`respuestas_usadas`.

`GestorDialogo.responder()` evalúa las reglas **en orden** y aplica la primera
que coincida.

| # | Condición | Acción |
|---|---|---|
| R1 | Intención `reiniciar` | Limpia el estado y confirma |
| R2 | Hay `aclaracion_pendiente` y el mensaje la resuelve | Completa la acción que quedó pendiente |
| R3 | Confianza < τ, **hay** tema y existe `ultima_intencion` (elipsis) | Aplica `ultima_intencion` al tema nuevo |
| R4 | Confianza < τ y no aplica R3 | Sin tema: `fuera_dominio`. Con tema: pide aclarar la intención |
| R5 | p1 − p2 < 0.15 entre dos intenciones de contenido | Pregunta "¿quieres X o Y?" y guarda la pendiente |
| R6 | Intención de contenido sin tema | Usa `tema_actual`; si no hay, pide el tema y guarda la intención |
| R7 | `diferencias` | 2 temas: compara. 1 tema: contra `tema_actual`. 0 temas: `tema_anterior` vs `tema_actual`. Si falta, pide aclaración |
| R8 | La combinación tema+intención no existe en la base | `sin_contenido` y sugiere las intenciones que sí tiene ese tema |
| R9 | Intenciones sociales (`saludo`, `despedida`, `agradecimiento`, `capacidades`, `sobre_el_bot`) | Usa `generales`, **sin** tocar `tema_actual` |

**Por qué R3 va antes que R4.** "¿Y la RAM?" es un mensaje casi sin señal de
intención: el clasificador no puede saber si pide definición, funcionamiento o
utilidad, así que su confianza es baja. Pero el usuario **sí** dijo de qué
quiere hablar. Tratarlo como fuera de dominio sería absurdo. La elipsis se
resuelve heredando la intención del turno anterior.

**Por qué R9 no toca `tema_actual`.** Si el usuario dice "gracias" en medio de
una conversación sobre la CPU y luego pregunta "¿y cómo funciona?", debe seguir
hablando de la CPU. Un agradecimiento no cambia de tema.

---

## 5. Cinco conversaciones de ejemplo

### Conversación 1 — Cadena de contexto (la del guion de la demo)

```
Usuario: hola
Bot:     ¡Hola! Soy CompuGuía. Puedo explicarte fundamentos de computación,
         componentes, historia y temas actuales como la IA. ¿Qué te gustaría saber?
         [intención: saludo, p=0.97 · tema: — · regla: R9]

Usuario: ¿qué es la memoria RAM?
Bot:     La RAM es la memoria de trabajo temporal de la computadora...
         [intención: definicion, p=0.91 · tema: ram · regla: directa]

Usuario: ¿y cómo funciona?
Bot:     Guarda datos en celdas que se leen y escriben eléctricamente...
         [intención: funcionamiento, p=0.84 · tema: — → ram por contexto · regla: R6]

Usuario: ¿en qué se diferencia del disco duro?
Bot:     La RAM es volátil y rápida; el disco conserva los datos al apagar...
         [intención: diferencias, p=0.88 · temas: almacenamiento + ram (contexto) · regla: R7]

Usuario: gracias
Bot:     Con gusto. ¿Quieres saber de otro tema?
         [intención: agradecimiento, p=0.95 · regla: R9 · tema_actual sigue siendo ram]
```

### Conversación 2 — Elipsis

```
Usuario: ¿qué es la CPU?
Bot:     La CPU es el procesador, el "cerebro" que ejecuta las instrucciones...
         [definicion · cpu]

Usuario: ¿y la GPU?
Bot:     La GPU es un procesador especializado en cálculos en paralelo...
         [confianza 0.31 < τ, pero hay tema (gpu) y última intención (definicion)
          → regla R3: hereda definicion]

Usuario: ¿y la tarjeta madre?
Bot:     La tarjeta madre es la placa donde se conectan todos los componentes...
         [R3 otra vez: la elipsis se puede encadenar]
```

### Conversación 3 — Ambigüedad y su resolución

```
Usuario: háblame del software
Bot:     ¿Quieres que te dé la definición o ejemplos?
         [definicion p1=0.44 · ejemplos p2=0.39 · diferencia 0.05 < 0.15
          → regla R5, guarda aclaracion_pendiente]

Usuario: ejemplos
Bot:     Algunos ejemplos de software son el navegador Chrome, Word...
         [regla R2: el mensaje resuelve la pendiente, se ejecuta ejemplos sobre software]
```

### Conversación 4 — Fuera de dominio y reinicio

```
Usuario: ¿qué laptop me recomiendas para la escuela?
Bot:     No doy recomendaciones de compra ni precios. Pero sí puedo explicarte
         qué hace cada componente para que decidas con más información:
         ¿te cuento sobre la CPU o la RAM?
         [intención: fuera_dominio, p=0.86]

Usuario: va, la RAM. ¿para qué sirve?
Bot:     La RAM le permite a la computadora trabajar con varios programas a la vez...
         [utilidad · ram]

Usuario: olvida todo y empecemos de nuevo
Bot:     Listo, borré el contexto. ¿Sobre qué tema quieres aprender?
         [intención: reiniciar, p=0.93 · regla R1]

Usuario: ¿y cómo funciona?
Bot:     ¿De qué tema quieres saber cómo funciona? Puedo hablarte de la CPU,
         la RAM, el sistema operativo...
         [funcionamiento sin tema y sin tema_actual (se borró) → regla R6 pide el tema]
```

### Conversación 5 — Sobre el bot y combinación sin contenido

```
Usuario: ¿eres ChatGPT?
Bot:     No. Soy un clasificador de intenciones que un equipo de estudiantes
         entrenó con unas 400 frases de ejemplo. Elijo mi respuesta de una base
         escrita a mano; no genero texto nuevo ni consulto internet. ChatGPT es
         un modelo de lenguaje, una tecnología distinta y mucho más grande.
         [intención: sobre_el_bot, p=0.89 · regla R9]

Usuario: ¿cuál es la historia del bit?
Bot:     No tengo la historia de ese tema, pero sí puedo darte su definición
         o explicarte para qué sirve. ¿Cuál prefieres?
         [historia · bit_byte · la combinación no existe en respuestas.json → regla R8]
```

---

## 6. Casos de aclaración, resumidos

| Caso | Disparador | Qué pregunta el bot | Cómo se resuelve |
|---|---|---|---|
| Falta el tema | Intención de contenido, sin tema y sin `tema_actual` | "¿De qué tema?" | El usuario nombra un tema; R2 completa |
| Falta la intención | Confianza < τ pero hay tema | "¿Qué quieres saber de la RAM: su definición, cómo funciona...?" | El usuario elige; R2 completa |
| Dos intenciones empatadas | p1 − p2 < 0.15 | "¿Quieres la definición o ejemplos?" | El usuario dice una de las dos opciones |
| Comparación incompleta | `diferencias` con menos de 2 temas disponibles | "¿Con qué quieres comparar la RAM?" | El usuario da el segundo tema |
| Par sin contenido | `diferencias` de un par que no está en la base | "No tengo esa comparación, pero sí RAM contra disco duro" | Sugiere pares que sí existen |
| Combinación sin contenido | tema+intención no está en la base | "No tengo eso, pero sí su definición o ejemplos" | Sugiere las intenciones disponibles |

En todos los casos el bot **nunca inventa**. Si no tiene la respuesta, lo dice y
ofrece lo que sí tiene. Esta es una ventaja honesta frente a un modelo
generativo: el bot no puede alucinar porque no genera texto.

---

## 7. Confusiones esperadas (hipótesis para el análisis de errores)

Se anotan **antes** de entrenar, para después confirmarlas o descartarlas con la
matriz de confusión. Esto convierte el análisis de errores en una prueba de
hipótesis y no en una lectura improvisada.

| Par | Por qué se espera confusión | Cómo se mitigó en el dataset |
|---|---|---|
| `tipos` ↔ `ejemplos` | Ambas piden una lista; el usuario usa "cuáles" para las dos | Frases con marcadores léxicos claros de cada lado |
| `definicion` ↔ `utilidad` | "¿Qué es X?" y "¿para qué sirve X?" comparten casi todas las palabras menos las decisivas | Se incluyeron pares casi idénticos que solo difieren en *qué es* / *para qué* |
| `historia` ↔ `dato_curioso` | Los datos curiosos suelen ser históricos | `dato_curioso` lleva marcadores propios: curioso, interesante, sorprendente |
| `actualidad` ↔ `historia` | "¿Cómo ha evolucionado?" es genuinamente ambigua | Se dejó ambigua a propósito: debe disparar R5 |
| `definicion` ↔ `funcionamiento` | "¿Qué es y cómo funciona?" | Se fijó la prioridad: *cómo* manda hacia `funcionamiento` |
| `capacidades` ↔ `sobre_el_bot` | Las dos hablan del bot | `capacidades` pregunta por temas; `sobre_el_bot` por naturaleza |
| `fuera_dominio` ↔ cualquiera | El soporte técnico menciona componentes reales ("mi RAM no sirve") | Se incluyeron frases de soporte que **sí** nombran temas del dominio |

---

## 8. Lo que este diseño deja fuera, a propósito

- **Sin generación de texto.** Las respuestas están escritas a mano. Es la
  diferencia de fondo con un LLM y hay que poder explicarla.
- **Sin memoria entre sesiones.** El estado vive en memoria del proceso; si la
  API se reinicia, se pierde. Documentado como limitación.
- **Un solo tema activo.** No se sostienen dos hilos a la vez ("y volviendo a
  lo de la CPU...").
- **Sin negación.** "No me interesa la RAM, háblame de la CPU" detectaría los
  dos temas sin entender el "no".
- **Sin corrección ortográfica real.** Los n-gramas de caracteres toleran
  erratas, pero no hay corrector.
