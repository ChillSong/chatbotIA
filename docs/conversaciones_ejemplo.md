# Conversaciones de ejemplo

Las seis conversaciones de la seccion 10 de la especificacion, ejecutadas contra el bot real. **Este archivo lo genera un programa**
(`python scripts/generar_conversaciones.py`): las respuestas son las que el bot dio, no las que nos gustaria que diera.

Modelo: `svm_lineal_calibrada`, umbral tau = 0.30, margen = 0.15.

La columna *Regla* dice cual de las nueve reglas de contexto produjo la respuesta, con la intencion que predijo el clasificador y su probabilidad. Que esa informacion exista para cada turno es lo que permite explicar cualquier contestacion del bot.

Ninguna frase del guion aparece en `data/train.csv`; el script lo verifica antes de empezar.

## 1. Tres maneras distintas de pedir lo mismo

La intencion se aprende, no se busca por palabras clave: tres frases sin vocabulario en comun piden la misma cosa y el clasificador las manda a `definicion`.

| Turno | Usuario | Bot | Regla |
|---|---|---|---|
| 1 | a ver, ¿qué viene siendo la memoria RAM? | Es el espacio donde viven los programas mientras corren. Cuando abres una aplicación, se copia del disco a la RAM, porque el procesador necesita acceder a ella muchísimo más rápido de lo que el disco puede dar. | `R6` (definicion, p=0.51) |
| 2 | explicame el concepto de memoria RAM | La memoria RAM es la memoria de trabajo de la computadora: ahí se guarda temporalmente lo que estás usando en este momento. Es muy rápida, pero volátil: al apagar el equipo se borra todo lo que tenía. | `R6` (definicion, p=0.33) |
| 3 | dime de que se trata la RAM | RAM significa memoria de acceso aleatorio, y el nombre viene de que se puede leer cualquier dato directamente, sin recorrer los anteriores. Es la mesa de trabajo del procesador: ahí tiene a la mano los programas abiertos y sus datos. | `R6` (definicion, p=0.45) |

## 2. Cadena de tres turnos: el tema se arrastra solo

El usuario nombra el tema una sola vez. Los turnos siguientes no lo repiten y el gestor lo toma del estado de la conversacion.

| Turno | Usuario | Bot | Regla |
|---|---|---|---|
| 1 | me explicas qué es el hardware | Es el cuerpo de la computadora. El hardware da la capacidad física de calcular, recordar y mostrar; el software decide qué hacer con esa capacidad. Ninguno de los dos sirve sin el otro. | `R6` (definicion, p=0.72) |
| 2 | ¿y cómo funciona? | Cada pieza hace una cosa y se la pasa a la siguiente. La fuente convierte la corriente de la pared en voltajes que los componentes toleran, el procesador calcula, la RAM sostiene los datos en uso y los periféricos traducen entre el mundo físico y los números binarios. | `R6` (funcionamiento, p=0.87) |
| 3 | ¿en qué se diferencia del software? | El hardware es lo físico, lo que puedes tocar: procesador, memoria, teclado. El software son las instrucciones, los programas. El hardware da la capacidad de calcular y el software decide qué calcular. Ninguno sirve sin el otro. | `R7` (diferencias, p=0.85) |

## 3. Elipsis: el usuario solo dice el tema nuevo

"¿y la RAM?" no es una pregunta completa: no dice que se quiere saber. La regla R3 hereda la intencion del turno anterior.

| Turno | Usuario | Bot | Regla |
|---|---|---|---|
| 1 | oye, ¿qué es la CPU? | La CPU, o unidad central de procesamiento, es el procesador: el componente que ejecuta las instrucciones de los programas. Se le llama el cerebro de la computadora porque es donde se hacen los cálculos y se toman las decisiones lógicas. | `R6` (definicion, p=0.77) |
| 2 | ¿y la RAM? | La memoria RAM es la memoria de trabajo de la computadora: ahí se guarda temporalmente lo que estás usando en este momento. Es muy rápida, pero volátil: al apagar el equipo se borra todo lo que tenía. | `R3` (diferencias, p=0.42) |

## 4. Ambiguedad: el bot pregunta en vez de adivinar

Cuando dos intenciones quedan a menos de 0.15 de probabilidad, o cuando falta el tema, el bot pide la aclaracion y la resuelve en el turno siguiente con la regla R2.

| Turno | Usuario | Bot | Regla |
|---|---|---|---|
| 1 | ¿y para qué sirve? | ¿Sobre qué tema, exactamente? Mis temas van de los fundamentos (hardware, software, bits) a los componentes, la historia y la actualidad de la computación. | `R6` (utilidad, p=0.86) |
| 2 | del almacenamiento | Sirve para que tu trabajo siga existiendo después de apagar la computadora. Es la única parte del equipo cuyo contenido es verdaderamente tuyo y, por lo mismo, la única que de verdad conviene respaldar. | `R2` (definicion, p=0.18) |

## 5. Fuera del dominio

El bot tiene una frontera y la reconoce: precios, soporte tecnico y cualquier cosa ajena a la computacion se responden diciendo que no es su tema, sin inventar.

| Turno | Usuario | Bot | Regla |
|---|---|---|---|
| 1 | ¿me recomiendas una laptop para edición de video? | Esa pregunta se sale de mi especialidad. No doy soporte técnico, no enseño a programar, no recomiendo compras ni consulto noticias. Lo que sí puedo es explicarte cómo funciona una computadora por dentro. ¿Le entramos? | `R9` (fuera_dominio, p=0.58) |
| 2 | ¿quién ganó el partido de ayer? | Eso está fuera de lo que sé. Me especializo en introducción a la computación: fundamentos, componentes, historia y temas actuales como la inteligencia artificial. ¿Te ayudo con algo de eso? | `R9` (fuera_dominio, p=0.60) |

## 6. Reinicio: despues de borrar el contexto hace falta el tema

Tras `reiniciar`, la misma pregunta de seguimiento que antes funcionaba ya no tiene de donde sacar el tema, y el bot lo pide.

| Turno | Usuario | Bot | Regla |
|---|---|---|---|
| 1 | ¿qué es el disco duro? | Es el archivero de la computadora: guarda todo a largo plazo, aunque sacar cosas de él sea más lento que tenerlas en la mesa de trabajo. Cuando abres un archivo, en realidad se copia del almacenamiento a la RAM. | `R6` (definicion, p=0.66) |
| 2 | olvida todo y empecemos otra vez | Hecho, empezamos de cero. ¿Qué te gustaría saber? | `R1` (reiniciar, p=0.84) |
| 3 | ¿y cómo funciona? | ¿De qué tema quieres saber eso? Puedo hablarte del procesador, la memoria RAM, el almacenamiento, el sistema operativo, la inteligencia artificial y varios más. | `R6` (funcionamiento, p=0.87) |
