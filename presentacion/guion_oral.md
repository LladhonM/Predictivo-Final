# Guion oral: «¿Sale a horario?» (15 minutos)

Lo que hay que decir en cada diapositiva, con su tiempo. La presentación tiene **42 diapositivas: 35 principales y 7 de anexo** (el 2026-12-14 se fusionaron en Canva la hora del día, la congestión y el clima en una sola diapositiva, y la partición con el baseline en otra).

El texto tiene unas 1.400 palabras: **leído de corrido a ritmo tranquilo (130 palabras por minuto) son unos 11 minutos**. Los tiempos de cada diapositiva suman además las pausas, los cambios de diapositiva y el tiempo de señalar los gráficos, y llegan a **13:10**. Quedan **1:50 de margen** sobre los 15 minutos.

No hace falta decirlo palabra por palabra. Lo importante son las frases en **negrita**: son los golpes de cada diapositiva.

## Puntos de control

Mira el reloj en estas diapositivas. Si vas más de 30 segundos atrasado, aplica los recortes del final.

| Al terminar la diapositiva | Deberías ir por | Sección |
|---|---|---|
| 6 · En producción | **1:50** | Problema |
| 9 · La regla | **2:55** | Datos |
| 15 · Tormentas | **5:10** | EDA |
| 27 · Modelo final | **9:50** | Modelo |
| 35 · Conclusiones | **13:10** | Cierre |

El anexo (diapositivas 36 a 42) **no se presenta**: queda para las preguntas.

---

## PROBLEMA (≈ 1:50)

### 1 · Portada · 20 s → 0:20

> Este es el vuelo UA1812, de Denver a San Francisco. Sale en dos horas. **¿Sale a horario?** Esa es la pregunta de este trabajo: predecir, dos horas antes de cada vuelo, si se va a cancelar o a demorar. Al final les cuento qué pasó con este vuelo.

### 2 · 1 de cada 5 · 10 s → 0:30

> **Uno de cada cinco vuelos** en Estados Unidos sale con quince minutos o más de demora.

*(Pausa de un segundo después del número.)*

### 3 · 1 de cada 70 · 10 s → 0:40

> Y **uno de cada setenta** se cancela.

### 4 · Cuando el avión no llega · 20 s → 1:00

> Y cuando el avión no llega, **ya es tarde**. Dos horas antes, en cambio, todavía se puede actuar: cambiar el gate, la tripulación o el avión, o avisarle al pasajero antes de que salga de su casa.

### 5 · Dos probabilidades · 30 s → 1:30

> Entonces, el caso: el centro de operaciones de la aerolínea recibe, para cada vuelo y dos horas antes, **dos probabilidades**. C, que se cancele. D, que, si sale, salga demorado. Las separo porque no es lo mismo avisar "tu vuelo sale cuarenta minutos tarde" que "tu vuelo se cancela". Juntas dan los tres estados del tablero: a tiempo, demorado o cancelado.

### 6 · En producción · 20 s → 1:50

> En producción funcionaría así: cada quince minutos, para los vuelos que salen en dos horas, se toma el estado de la red, se calculan las variables y sale **una lista de vuelos ordenada por riesgo**. Todo lo que usa el modelo está disponible en tiempo real.

---

## DATOS (≈ 1:05)

### 7 · Cuatro fuentes · 25 s → 2:15

> Para eso crucé **cuatro fuentes públicas**. Los vuelos del BTS, la base oficial de puntualidad de Estados Unidos, que trae la matrícula de cada avión. El clima de los METAR, el reporte meteorológico de cada aeropuerto. El registro de aviones de la FAA. Y los avisos de tráfico de la FAA, que obtuve con scraping propio.

### 8 · Recorte · 15 s → 2:30

> El recorte: los treinta aeropuertos con más salidas, que son el 65% del tráfico, de enero de 2022 a mayo de 2026. Son **diecinueve millones de vuelos** a predecir.

### 9 · La regla · 25 s → 2:55

> Y una regla que no se negocia: **todo lo que usa el modelo ocurrió antes del corte**, dos horas antes de la salida. Lo que pasa después no puede cambiar ninguna variable. Lo verifican veintisiete tests automáticos. Esta regla es la que hace que el modelo sirva en la realidad.

---

## EDA (≈ 2:15)

### 10 · Herencia · 20 s → 3:15

> ¿Qué muestran los datos? Primero: **el 39% de los minutos de demora se hereda del vuelo anterior**. Es la causa número uno. Así que la pregunta clave es: ¿dónde está el avión que va a hacer tu vuelo?

### 11 · Dónde está el avión · 25 s → 3:40

> Y la respuesta separa muchísimo. Si dos horas antes tu avión debía haber salido de otro aeropuerto y no salió, **el 81% de esos vuelos sale demorado**. Si ya aterrizó, solo el 13%. Es la señal más fuerte de todo el proyecto.

### 12 · Cuánto atraso trae · 20 s → 4:00

> Cuánto atraso trae también importa: con 45 a 90 minutos, el 58% sale demorado. Con más atraso la tasa baja, porque la aerolínea cambia de avión o cancela. **Es una relación no lineal**, y eso va a importar en el modelo.

### 13 · Hora, congestión y clima · 35 s → 4:35

*(Tres gráficos en una diapositiva: arriba a la izquierda la hora, arriba a la derecha la congestión, abajo el clima. Señala cada uno al nombrarlo.)*

> La demora también se contagia durante el día: **8% a las seis de la mañana, 31% a las siete de la tarde**. Si hay **más de veinte vuelos trabados** en el aeropuerto, el 64% sale demorado. Y con **tormenta** en el origen, 61% de demoras y 6% de cancelaciones: una señal fuerte, pero poco frecuente.

### 14 · Avisos de la FAA · 15 s → 4:50

> Y los avisos de la FAA: con un Ground Stop o un programa de demoras anunciado, **48% de demoras, contra 19%** sin aviso. Esto no está en el itinerario.

### 15 · Tormentas · 20 s → 5:10

> Por último, las cancelaciones llegan juntas: **el 5% de los días concentra un tercio** de las cancelaciones. El peor día de la serie, el 25 de enero de 2026, con un 34% de vuelos cancelados, quedó en la prueba: el modelo se evaluó en condiciones extremas.

**✔ Punto de control: 5:10.**

---

## MODELO (≈ 4:40)

### 16 · Separador · 5 s → 5:15

> Pasemos al modelo.

### 17 · Dos modelos · 25 s → 5:40

> Son **dos modelos encadenados**. C estima la probabilidad de cancelación sobre todos los vuelos. D estima la de demora, pero solo sobre los vuelos que salen, porque un vuelo cancelado no tiene demora de salida. Multiplicándolas salen las tres probabilidades.

### 18 · Métrica · 30 s → 6:10

> La métrica principal es la **log-loss**: mide qué tan buenas son las probabilidades y castiga mucho equivocarse con confianza. La elegí porque las probabilidades se usan para decidir. ¿Por qué no accuracy? Porque en cancelaciones, decir **"nunca se cancela nada" da 99,2% de accuracy** sin predecir nada.

### 19 · Partición y baseline · 35 s → 6:45

*(Arriba, el diagrama de la partición; abajo, el 0,06 del baseline.)*

> La validación respeta el tiempo: entreno con 2022 y 2023 y valido en 2024; entreno hasta 2024 y valido en 2025. Y la prueba, enero a mayo de 2026, **la miré una sola vez**, al final. ¿Contra qué comparo? Contra el itinerario: la tasa histórica por aerolínea, aeropuerto, hora y mes. Explica apenas el 6% de la incertidumbre. **El itinerario casi no sabe nada: lo que importa es lo que pasa ese día.**

### 20 · «Un modelo demasiado bueno es una alarma» · 10 s → 6:55

> Y acá está el riesgo más grande: **un modelo demasiado bueno es una alarma**. Lo difícil no fue modelar, fue no hacer trampa sin querer.

### 21 · Cadenas inconsistentes · 30 s → 7:25

> La trampa más grande fueron las cadenas del avión inconsistentes: el avión anterior no termina en nuestro aeropuerto. **Son el 3% de los vuelos, pero el 40% de las cancelaciones.** Pasa porque el BTS registra el avión que terminó volando, no el planificado: el cambio de avión es una huella de la disrupción. Las excluí y queda como limitación.

### 22 · Otras cuatro trampas · 20 s → 7:45

> Hubo otras cuatro trampas, todas corregidas. Y para estar seguro hice una **auditoría cruzada**: Gemini, un modelo de otro laboratorio, revisó el código por separado y encontró cinco problemas, que también corregí.

### 23 · Ablación · 30 s → 8:15

> ¿Cuánto vale cada fuente? Con el algoritmo fijo, fui agregando los bloques de información de a uno. El salto lo da **el avión que llega**: baja la log-loss un 22% en demoras y un 21% en cancelaciones. **La información le gana al algoritmo.**

### 24 · GO/NO-GO · 25 s → 8:40

> Cada fuente tuvo que ganarse su lugar, con un criterio **fijado antes de correr**: mejorar en 2024 y en 2025, y al menos un 0,1%. Casi todo pasó. El registro de aviones de la FAA quedó afuera en cancelaciones.

### 25 · Algoritmos · 25 s → 9:05

> Con las mismas variables comparé cuatro algoritmos. **Los árboles le ganan a la regresión logística**: 15% en demoras y 6% en cancelaciones, por esas relaciones no lineales que vimos. Entre árboles, las diferencias son chicas.

### 26 · TabPFN · 30 s → 9:35

> Y probé TabPFN, un **modelo fundacional para tablas**: una red preentrenada que aprende de los datos que recibe como contexto, sin entrenarse desde cero. **Con un tercio de los datos, le ganó a LightGBM** en los dos años: 0,7% en demoras y 5% en cancelaciones.

### 27 · Modelo final · 15 s → 9:50

> Así quedó el modelo final, elegido en validación: para demoras, TabPFN; para cancelaciones, **el promedio de TabPFN y LightGBM**. Entrenado con 2022 a 2025.

**✔ Punto de control: 9:50.**

---

## RESULTADOS (≈ 2:50)

### 28 · La prueba · 30 s → 10:20

> La prueba, mirada una sola vez: en demoras, la log-loss **baja un 26%** contra el baseline; en cancelaciones, **un 46%**. Y los intervalos de confianza, remuestreando días, no tocan el cero: **la mejora no es suerte.**

### 29 · Calibración · 25 s → 10:45

> En demoras, la calibración es casi perfecta: predice en promedio 21,9% y pasa 21,5%. En cancelaciones **subestima un poco**, porque 2026 tuvo más cancelaciones que 2025. No la recalibré con la prueba, porque sería hacer trampa: queda como mejora.

### 30 · Negocio · 25 s → 11:10

> En términos de negocio: **de cada diez alertas de demora, casi ocho son reales**, y se anticipa casi la mitad de las demoras. En cancelaciones, el 10% de vuelos más riesgoso concentra el 83% de las cancelaciones.

### 31 · Enero de 2026 · 15 s → 11:25

> Y **rinde más cuando más importa**: en enero, el mes de la tormenta, el modelo de cancelaciones es 58% mejor que el baseline.

### 32 · SHAP · 20 s → 11:45

> ¿Qué mira el modelo? En demoras, sobre todo **el avión que llega**. En cancelaciones, **la congestión**. Tiene sentido: la demora se hereda del avión; la cancelación responde al estado de la red.

### 33 · El UA1812 · 30 s → 12:15

> Volvamos al UA1812. A las 11:35, su avión había aterrizado la noche anterior, pero Denver tenía 59 vuelos trabados. El modelo dijo: 0,1% de cancelación y 52% de demora, **alerta de demora**. ¿Qué pasó? **Salió diecinueve minutos tarde.** Y aclaro: lo elegí con una regla fija, antes de mirar la predicción.

### 34 · Límites y mejoras · 25 s → 12:40

> Los límites: el modelo no sabe lo que pasa en las dos horas siguientes, ni cuál era el avión planificado, ni cuándo se decidió una cancelación, y usa clima observado, no pronóstico. Las mejoras: sumar el pronóstico y datos de tripulación, probar otros horizontes y recalibrar con meses recientes.

---

## CIERRE (≈ 0:30)

### 35 · Conclusiones · 30 s → 13:10

> Me quedo con tres ideas. Uno: **lo que pasa ese día le gana al itinerario**, y el avión que llega es la mejor señal. Dos: con criterios fijados antes y una sola mirada a la prueba, la log-loss bajó **26% en demoras y 46% en cancelaciones**. Tres: un modelo fundacional, **TabPFN, le ganó a LightGBM con un tercio de los datos**. Gracias.

**✔ Punto de control: 13:10.**

---

## Si vas atrasado: recortes en orden

No cambian las diapositivas: se quedan en pantalla y solo dices menos. Aplícalos de arriba hacia abajo hasta recuperar el tiempo.

| # | Recorte | Ahorra |
|---|---|---|
| 1 | **31 (enero):** solo "Y rinde más en enero, el mes de la tormenta." | 10 s |
| 2 | **25 (algoritmos):** solo "Los árboles le ganan a la logística, por las relaciones no lineales." | 15 s |
| 3 | **22 (otras trampas):** solo "Hubo otras cuatro trampas, y una auditoría de Gemini por separado." | 10 s |
| 4 | **34 (límites):** di solo los límites y salta las mejoras (las ven en la diapositiva). | 10 s |

**Nunca recortes:** 9 (la regla), 11 (el avión), 21 (la trampa), 23 (la ablación), 26 (TabPFN), 28 (la prueba), 33 (el protagonista) y 35 (las conclusiones). Son el esqueleto del argumento.

## Consejos para el día

- **Ensaya una vez con cronómetro** y anota en qué punto de control llegaste.
- **Después de cada número gigante (diapositivas 2, 3, 11), haz una pausa de un segundo.** El golpe necesita silencio.
- **En las diapositivas 13 y 19, señala cada gráfico al nombrarlo:** tienen más de un mensaje.
- **No leas la diapositiva:** el texto de la pantalla complementa lo que dices, no lo repite.
- **Si te interrumpen con una pregunta**, respóndela corto y di "lo vemos en detalle en el anexo" si es larga.
- **El cierre se dice sin mirar la pantalla.** Son tres frases: apréndelas de memoria.
