# El dataset de CompuGuía

Documenta de dónde salieron las frases, qué significa cada etiqueta, cómo se
revisó la calidad y cuál es la distribución resultante.

Fecha: 2 de diciembre de 2026.

---

## 1. Los dos conjuntos

| Conjunto | Archivo | Tamaño | Quién lo escribió | Para qué se usa |
|---|---|---|---|---|
| Entrenamiento | `data/train.csv` | **400** frases, 16 × 25 | El equipo, con frases candidatas propuestas por Claude Code y revisadas a mano | Entrenar y validar con validación cruzada |
| Prueba | `data/test.csv` | ~90 frases, 16 × 5-6 | **Un integrante que no leyó `train.csv`** | Evaluación final, **una sola vez** |

> **Estado al 2 de diciembre de 2026: `data/test.csv` todavía no existe.**
> Es lo único que bloquea la Fase 7 (notebook y evaluación final). Las
> instrucciones para escribirlo están en
> `docs/instrucciones_test.md`. No lo puede escribir ni Claude Code ni quien
> haya trabajado en `train.csv`: ver §5.

Formato de los dos archivos, en UTF-8:

```csv
texto,intencion
"¿qué es la memoria ram?",definicion
"y eso quien lo invento",historia
```

El campo `texto` va entre comillas dobles porque muchas frases llevan comas.

---

## 2. Procedencia de las frases

Las 400 frases de `train.csv` se produjeron así:

1. **Fase 1 primero.** Antes de escribir una sola frase se definió el
   significado operativo de cada intención en
   `docs/diseno_conversacional.md`, incluidas las fronteras entre las clases
   que se confunden. Sin eso, etiquetar es adivinar.
2. **Generación de candidatas con Claude Code**, con tres restricciones
   explícitas por intención: repartir los temas, variar el registro e incluir
   frases sin tema.
3. **Revisión automática** con `scripts/revisar_dataset.py`, que detectó dos
   problemas reales (§4).
4. **Corrección a mano** de esos dos problemas.

**Honestidad sobre el proceso.** Las frases fueron propuestas por un modelo de
lenguaje y revisadas por el equipo, no escritas una por una a mano. Esto se
declara porque cambia cómo hay que leer los resultados:

- **Riesgo que introduce:** un modelo tiende a producir frases más
  gramaticales y más uniformes que un usuario real. El dataset puede ser *más
  fácil* que el uso real.
- **Cómo se compensa:** `test.csv` lo escribe una persona a mano, sin ver
  `train.csv`. La diferencia entre las métricas de validación cruzada y las de
  prueba es justamente la medida de ese riesgo, y se comenta en el reporte.
- **Lo que no se hizo:** no se usó ningún modelo de lenguaje para clasificar,
  responder ni etiquetar. El clasificador del proyecto se entrena desde cero
  con estas frases.

---

## 3. Definición de cada etiqueta

Las 16 intenciones, con su criterio de decisión resumido. La definición
completa, con ejemplos y fronteras, está en `docs/diseno_conversacional.md` §3.

| Etiqueta | El usuario pide | Señal léxica típica |
|---|---|---|
| `saludo` | abrir la conversación | hola, buenas, qué onda |
| `despedida` | cerrarla | adiós, nos vemos, bye |
| `agradecimiento` | agradecer | gracias, me sirvió |
| `definicion` | **qué es** algo o **quién fue** alguien | qué es, define, qué significa |
| `funcionamiento` | **cómo** trabaja por dentro | cómo funciona, cómo opera |
| `tipos` | **categorías** o partes | tipos, clases, cuáles son, se divide |
| `ejemplos` | **casos concretos** | ejemplos, como cuáles, menciona |
| `diferencias` | **comparar dos** conceptos | diferencia, se distinguen, qué es mejor |
| `historia` | **cuándo, quién, cómo surgió** | cuándo se inventó, origen, quién creó |
| `utilidad` | **para qué sirve**, por qué importa | para qué, por qué es importante, ventajas |
| `dato_curioso` | algo **llamativo** | curioso, interesante, sorpréndeme |
| `actualidad` | **qué hay de nuevo**, hacia dónde va | nuevo, actual, futuro, tendencia |
| `capacidades` | **qué temas** cubre el bot | qué sabes, ayuda, de qué puedes hablar |
| `sobre_el_bot` | **qué es** el bot | eres una IA, eres ChatGPT, cómo funcionas tú |
| `reiniciar` | **borrar el contexto** | reinicia, olvida, empecemos de nuevo |
| `fuera_dominio` | algo **ajeno** al dominio | precios, soporte técnico, clima, recetas |

### Las decisiones de etiquetado difíciles

Se fijaron **antes** de etiquetar, para que el criterio fuera consistente:

| Caso | Decisión | Por qué |
|---|---|---|
| "hola, ¿qué es la RAM?" | `definicion` | Si el mensaje trae una pregunta real, la pregunta manda; el saludo es cortesía |
| "gracias, adiós" | `despedida` | La despedida explícita gana sobre el agradecimiento |
| "¿quién fue Alan Turing?" | `definicion`, no `historia` | El tema **es** la persona: se pide su ficha |
| "¿quién inventó el mouse?" | `historia`, no `definicion` | El tema es un objeto; se pide el hecho histórico |
| "¿qué es y para qué sirve X?" | `definicion` | La definición ya ubica el concepto |
| "¿cómo funcionas?" | `sobre_el_bot`, no `funcionamiento` | El tema es el bot, no un tema del dominio |
| "mi laptop no prende" | `fuera_dominio` | Es soporte técnico, pertenece a otra temática |
| "¿cuánto cuesta un procesador?" | `fuera_dominio` | Precios, aunque mencione un tema del dominio |

Las últimas dos son deliberadas: hay **7 frases de `fuera_dominio` que sí
mencionan temas del dominio** ("mi teclado no escribe", "mi computadora está
lenta", "¿dónde compro una tarjeta gráfica barata?"). Sin ellas el modelo
aprendería "si menciona un componente, no es fuera de dominio", que es falso y
rompería en la demo.

---

## 4. Revisión de calidad

`python scripts/revisar_dataset.py` comprueba cinco cosas y devuelve código de
salida distinto de cero si alguna falla. Al 2 de diciembre de 2026 **pasa todas**.

### Lo que encontró y se corrigió

| Hallazgo | Detalle | Corrección |
|---|---|---|
| Duplicado exacto | `"hola"` y `"¿hola?"` normalizan al mismo texto | `"¿hola?"` → `"qué gusto saludarte"` |
| Casi-colisión entre clases | `"¿cómo funcionas?"` [`sobre_el_bot`] a 0.96 de similitud con `"¿cómo funciona?"` [`funcionamiento`]: solo las separaba una **s** final | → `"¿tú cómo funcionas?"`, que da una señal léxica propia |

### Lo que encontró y se decidió conservar

El script distingue dos cosas que una sola medida de similitud confunde:

- **Pares contradictorios:** parecidos en caracteres **y** en palabras de
  contenido, con etiqueta distinta. Son errores. Hay **0**.
- **Pares de frontera:** parecidos en caracteres pero distintos en las palabras
  que deciden la intención. Son **deseables**. Hay **4**:

| Similitud de caracteres | Similitud de palabras | Par |
|---|---|---|
| 0.89 | 0.50 | "qué es la inteligencia artificial" [`definicion`] vs "usas inteligencia artificial" [`sobre_el_bot`] |
| 0.88 | 0.50 | "cómo funciona internet" [`funcionamiento`] vs "cómo nació internet" [`historia`] |
| 0.87 | 0.60 | "cuál es la utilidad de la computación cuántica" [`utilidad`] vs "cuál es el futuro de la computación cuántica" [`actualidad`] |
| 0.87 | 0.33 | "cómo funciona" [`funcionamiento`] vs "tú cómo funcionas" [`sobre_el_bot`] |

Estos pares son la razón por la que el TF-IDF de palabras hace falta. Un modelo
que solo viera n-gramas de caracteres no podría separarlos: comparten el 87-89 %
de sus caracteres. El TF-IDF de palabras sí, porque *funciona* / *nació* y
*utilidad* / *futuro* son tokens distintos. Y al contrario, el de caracteres es
el que permite acertar en `"komo funciona la ram"`. Los dos se necesitan, y por
eso van unidos con `FeatureUnion`.

Hay además **11 pares parecidos dentro de la misma etiqueta**
(`"gracias"` / `"graciass"`, `"para que sirve"` / `"pa que sirve"`). No son
errores: son las erratas y variantes de registro que se pidieron a propósito.

---

## 5. La regla del conjunto de prueba

`data/test.csv` **no lo escribe quien trabajó en `train.csv`, ni Claude Code.**

- **Versión sencilla:** es el examen. Si el que lo escribe ya vio las preguntas
  de estudio, va a escribir variantes de lo mismo y la calificación saldrá
  inflada.
- **Versión técnica:** cualquier información del conjunto de prueba que influya
  en el ajuste del modelo es **fuga de datos**. Incluye el vocabulario del
  TF-IDF, y por eso el vectorizador va dentro del `Pipeline` y se ajusta solo
  con train. Pero también incluye la elección de hiperparámetros, el umbral de
  confianza y la lista de palabras vacías: si cualquiera de esas decisiones se
  toma mirando los resultados de prueba, las métricas dejan de estimar el
  desempeño con frases nuevas.

Consecuencias prácticas en este repositorio:

- Ninguna decisión del proyecto se tomó mirando `test.csv`. No existe todavía.
- Solo `src/modelo/evaluar.py` y la última celda del notebook lo leen.
- El umbral de confianza se calcula con `cross_val_predict` sobre **train**.
- `scripts/revisar_dataset.py` no lo abre.

---

## 6. Distribución resultante

**400 frases, 16 intenciones, exactamente 25 cada una.** Las clases están
perfectamente balanceadas, así que el `accuracy` y el `F1 macro` son
comparables entre sí y no hay clase mayoritaria que infle el resultado.

### Por intención

| Intención | Frases | Con tema | Sin tema | Temas distintos | Concentración máxima |
|---|---|---|---|---|---|
| `definicion` | 25 | 24 | 1 | 20 | 8 % |
| `funcionamiento` | 25 | 21 | 4 | 18 | 10 % |
| `tipos` | 25 | 21 | 4 | 17 | 14 % |
| `ejemplos` | 25 | 18 | 7 | 15 | 17 % |
| `diferencias` | 25 | 17 | 8 | 17 | 29 % |
| `historia` | 25 | 16 | 9 | 14 | 12 % |
| `utilidad` | 25 | 17 | 8 | 16 | 12 % |
| `dato_curioso` | 25 | 15 | 10 | 14 | 13 % |
| `actualidad` | 25 | 14 | 11 | 10 | 21 % |
| `saludo` | 25 | 0 | 25 | 0 | — |
| `despedida` | 25 | 0 | 25 | 0 | — |
| `agradecimiento` | 25 | 2 | 23 | 1 | — |
| `capacidades` | 25 | 0 | 25 | 0 | — |
| `sobre_el_bot` | 25 | 9 | 16 | 5 | — |
| `reiniciar` | 25 | 0 | 25 | 0 | — |
| `fuera_dominio` | 25 | 7 | 18 | 6 | — |

La columna que importa es **concentración máxima**: qué porcentaje de las
frases con tema de esa intención hablan del tema más frecuente. Es la medida
del riesgo de atajo falso.

- Ninguna intención de contenido pasa del **29 %** (el límite que verifica el
  script es 35 %). Es decir, ningún tema domina ninguna intención.
- `diferencias` es la más concentrada, con 29 % en `almacenamiento`. Tiene
  sentido: "RAM contra disco duro" y "HDD contra SSD" son las comparaciones
  que un usuario real hace más. Se vigila en la matriz de confusión.
- En las intenciones sociales la concentración no se mide, porque un saludo o
  un reinicio no habla de ningún tema.

### Cobertura de temas

**22 de 22 temas** del dominio aparecen al menos una vez. Ningún tema queda sin
ejercitar el detector.

### Frases sin tema

**231 de 400** frases no mencionan ningún tema. No es un defecto: son las que
entrenan al clasificador para reconocer la intención **sin pistas del tema**,
que es exactamente lo que necesitan las reglas de contexto del gestor. Sin
ellas, "¿y cómo funciona?" o "¿por ejemplo?" no se clasificarían bien y las
reglas R3 y R6 nunca se activarían.

### Variedad de registro

Repartida a propósito entre las 400 frases:

| Registro | Ejemplos del dataset |
|---|---|
| Formal con signos completos | "¿Cuál es la definición de bit?" |
| Informal mexicano | "qué onda", "quiúbole", "algo chido que sepas de las tarjetas gráficas" |
| Sin signos ni acentos | "komo va eso hoy", "pa que sirve" |
| Con erratas realistas | "graciass", "en ke se diferencian", "kuando se invento la ram", "alguno ejemplos mas" |
| Telegráfico | "ayuda", "opciones", "sorpréndeme", "compáralos" |
| Dependiente del contexto | "¿y quién lo inventó?", "¿por ejemplo?", "¿son lo mismo?" |

---

## 7. Datos personales

**Ninguno.** No hay nombres de integrantes, correos, teléfonos ni datos de
terceros. Los únicos nombres propios son figuras históricas públicas (Turing,
Babbage, Ada Lovelace), productos (Windows, Linux, ChatGPT) e instituciones,
todos pertinentes al dominio.

---

## 8. Cómo reproducir la revisión

```bash
python scripts/revisar_dataset.py
```

Devuelve 0 si el dataset pasa y 1 si hay algo que revisar. Para ajustar cuándo
dos frases cuentan como casi duplicadas:

```bash
python scripts/revisar_dataset.py --umbral-similitud 0.90
```

Las pruebas automáticas que vigilan el dataset:

```bash
pytest tests/test_preprocesamiento.py tests/test_detector_temas.py -q
```

Entre otras cosas verifican que ninguna frase quede sin tokens al
preprocesarla, que los 22 temas aparezcan en `train.csv` y que ninguna frase
de `saludo`, `despedida` o `reiniciar` active un tema del dominio por accidente.
