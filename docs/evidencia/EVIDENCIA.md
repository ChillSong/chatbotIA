# Evidencia del entrenamiento (Fase 4)

Esta carpeta guarda la prueba de que el modelo se entrenó, qué resultados dio y
con qué decisiones. Sirve para el reporte y para la presentación.

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| `entrenamiento.txt` | Salida completa de `python -m src.modelo.entrenar` |
| `captura_entrenamiento.png` | La misma salida, como imagen (para pegar en el reporte) |
| `clasificacion_ejemplos.txt` | Salida de `python scripts/demo_clasificador.py` |
| `captura_clasificacion.png` | La misma salida, como imagen |
| `captura_metadata.png` | `modelos/metadata.json` como imagen, sin la curva del umbral |
| `dialogo_ejemplos.txt` | Salida de `python scripts/demo_dialogo.py` (Fase 5) |
| `captura_dialogo.png` | Cuatro conversaciones completas con la regla de cada turno |
| `consola_ejemplos.txt` | Salida de `python cli.py --debug` (Fase 6) |
| `captura_consola.png` | La misma sesión de consola, como imagen |
| `captura_navegador.png` | El chatbot funcionando en el navegador, con la depuración activada |
| `../figuras/comparacion_modelos.png` | Barras: F1 macro y accuracy de los dos modelos |
| `../figuras/curva_umbral.png` | F1 macro en función del umbral de confianza tau |

Las "capturas" son imágenes de texto generadas con matplotlib, no fotografías
de pantalla: dicen exactamente lo mismo que la terminal, pero se leen igual en
cualquier computadora y no dependen del tamaño de la ventana de nadie.

## Cómo regenerarlo todo

```bash
python -m src.modelo.entrenar | tee docs/evidencia/entrenamiento.txt
python scripts/demo_clasificador.py > docs/evidencia/clasificacion_ejemplos.txt
python scripts/demo_dialogo.py > docs/evidencia/dialogo_ejemplos.txt
python scripts/evidencia_entrenamiento.py
```

El tercer comando no reentrena: lee `modelos/metadata.json`. Con la semilla fija
(`RANDOM_STATE = 42`) el primero da siempre los mismos números.

## Resultados, en una tabla

| | Regresión logística | SVM lineal calibrada |
|---|---|---|
| F1 macro (CV, 5 particiones) | 0.7420 ± 0.0232 | **0.7381 ± 0.0316** |
| Accuracy (CV) | 0.7450 ± 0.0322 | 0.7475 ± 0.0429 |
| Log-loss (CV) | 1.5063 | **1.0247** |
| Tiempo de búsqueda completa | 2.56 s | 0.96 s |
| Mejor `C` | 1 | 1 |
| `min_df` | 1 | 1 |
| N-gramas de caracteres | sí | sí |

**Modelo elegido: SVM lineal calibrada.** La diferencia de F1 macro es 0.0039,
menor que el umbral de empate técnico de 0.01 fijado *antes* de entrenar, así
que se desempató por log-loss: 1.02 contra 1.51. Es decir, los dos aciertan
prácticamente igual, pero la SVM calibrada da probabilidades más honestas, y de
esas probabilidades depende el umbral de confianza que usa el gestor de diálogo
para decidir cuándo pedir aclaración.

Las barras de error de la figura `comparacion_modelos.png` se solapan: eso es
exactamente lo que significa "empate técnico" y es lo que justifica el criterio
de desempate en vez de cantar un ganador por 0.004.

**Umbral de confianza: tau = 0.30.** Salió del barrido sobre las probabilidades
de `cross_val_predict` en train, y cae dentro del rango aceptable (0.20–0.80),
así que no hubo que usar el valor de respaldo (0.40). La curva es plana entre
0.05 y 0.40 y se desploma a partir de 0.45: por encima de ese punto el bot
pediría aclaración tan seguido que dejaría de responder.

**Inferencia: 1.98 ms por frase.** Medido de una en una, que es como lo usará
el chatbot. No hay problema de velocidad.

## Cómo leer un F1 macro de 0.74

Son **16 clases** con 25 ejemplos cada una. Acertar al azar daría 0.0625. El
modelo acierta unas tres de cada cuatro veces, y la cifra es de validación
cruzada: cada frase la clasificó un modelo que no la había visto.

No es un número alto comparado con benchmarks publicados, y no debería serlo:
400 frases es un dataset pequeño, y varias intenciones comparten vocabulario a
propósito (`definicion` contra `utilidad`, `historia` contra `funcionamiento`).
Las hipótesis de confusión están pre-registradas en
`docs/diseno_conversacional.md` §7, escritas antes de entrenar, y se contrastan
en la Fase 7 con la matriz de confusión.

El gestor de diálogo no depende de acertar siempre: cuando la confianza baja de
tau, pregunta en vez de adivinar.

## Lo que esta evidencia NO es

No es la evaluación del modelo. Todo lo de aquí sale de **train**, por
validación cruzada. La evaluación de verdad ocurre una sola vez, en la Fase 7,
sobre `data/test.csv`, que escribe a mano un integrante del equipo que no ha
visto `train.csv`. Ninguna decisión de esta fase —modelo, hiperparámetros,
umbral— se tomó mirando test.

## Evidencia del gestor de diálogo (Fase 5)

`captura_dialogo.png` recoge cuatro conversaciones completas y, debajo de cada
respuesta, la regla que la produjo y por qué. Entre las cuatro se disparan las
**nueve** reglas:

| Regla | Veces | Turno donde se ve |
|---|---|---|
| R1 | 1 | "olvida todo y empecemos otra vez" |
| R2 | 2 | "del almacenamiento", "la definición" |
| R3 | 2 | "¿y la RAM?", "¿y la tarjeta grafica?" |
| R4 | 1 | "mmm pffs nrtk" |
| R5 | 1 | "¿qué hay de la nube?" → "¿su definición o su estado actual?" |
| R6 | 6 | la mayoría de las preguntas normales |
| R7 | 1 | "¿en qué se distingue de la memoria RAM?" |
| R8 | 1 | "cuéntame la historia de la tarjeta grafica" |
| R9 | 3 | saludo, agradecimiento, fuera de dominio |

Los dos turnos más útiles para la presentación:

- **Elipsis.** "¿cómo trabaja por dentro el procesador?" y luego "¿y la RAM?":
  el bot explica el funcionamiento de la RAM. El usuario no repitió la pregunta;
  el contexto la completó.
- **No inventar.** "cuéntame la historia de la tarjeta grafica": la base no
  tiene esa combinación, así que el bot lo dice y ofrece lo que sí tiene. Un
  modelo generativo habría inventado una historia plausible.

Ninguna frase de la demostración está en `train.csv`; el script lo verifica
antes de imprimir.

## Evidencia de las interfaces (Fase 6)

`captura_navegador.png` es una **captura de pantalla real** del navegador (las
demás son imágenes generadas). Muestra la misma conversación de tres turnos con
la casilla "Mostrar cómo decidió la respuesta" activada:

1. "¿qué es el procesador?" → regla **R6**, intención `definicion` (p = 0.43),
   tema detectado `cpu`.
2. "¿y cómo trabaja por dentro?" → regla **R6**, ningún tema en el mensaje, se
   aplica sobre `cpu` por contexto.
3. "¿y la RAM?" → regla **R3**: el clasificador dice `diferencias` con 0.42,
   pero el mensaje no es más que un tema, así que hereda `funcionamiento` del
   turno anterior y explica cómo funciona la RAM.

El tercer turno es el que conviene enseñar: se ve el número que justifica la
decisión 31 del documento de decisiones, en vivo y con el modelo real.

`captura_consola.png` es la misma conversación por `python cli.py --debug`, más
un `/reiniciar` que demuestra que el contexto se borra.
