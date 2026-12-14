# Guía de estudio: «¿Sale a horario?»

Todo lo que necesitas para exponer y defender el final de Análisis Predictivo (82.05). Los números salen de `reports/evaluacion_prueba.md`, `reports/eda_numeros.md`, `ESTADO.md` y la presentación final (`presentacion/sale_a_horario_final.pdf`).

## Cómo usar esta guía

1. Lee la idea en un minuto (§1) y memoriza los números clave (§2).
2. Repasa el hilo de la presentación (§3) y cada parte en orden (§4 a §10).
3. Practica en voz alta las preguntas difíciles (§11). Es la sección más importante para defender el trabajo.
4. Usa los modelos (§12), las métricas (§13) y el glosario (§14) como consulta.
5. Cierra con el checklist (§15).

---

## 1. La idea en un minuto

> Dos horas antes de cada vuelo que sale de los 30 aeropuertos más grandes de EE.UU., el modelo le entrega al centro de operaciones de la aerolínea **dos probabilidades**: que el vuelo **se cancele** (modelo C) y que, **si sale, salga con 15 minutos o más de demora** (modelo D). Usa solo información disponible en ese momento: dónde está el avión que va a hacer el vuelo, qué tan trabado está el aeropuerto, el clima observado y los avisos de tráfico de la FAA. En la prueba (enero a mayo de 2026, mirada una sola vez) reduce la log-loss un **26%** en demoras y un **46%** en cancelaciones frente a lo que dice el itinerario.

**Las tres conclusiones (diapositiva de cierre):**

1. Lo que pasa ese día le gana al itinerario: **el avión que llega** es la mejor señal.
2. Con criterios fijados antes y una sola mirada a la prueba: −26% de log-loss en demoras y −46% en cancelaciones.
3. Un modelo fundacional, **TabPFN**, le ganó a LightGBM con un tercio de los datos.

---

## 2. Los números que tienes que saber de memoria

| Qué | Número | Cómo decirlo |
|---|---|---|
| Vuelos demorados | **1 de cada 5** (≈ 21%) | "Uno de cada cinco vuelos sale con 15 minutos o más de demora." |
| Vuelos cancelados | **1 de cada 70** (1,46%) | En todos los vuelos de los 30 aeropuertos, 2022–2026. |
| Datos | 30,5 M vuelos del país · 19,8 M desde los 30 aeropuertos | Enero de 2022 a mayo de 2026. |
| Prueba | **1,78 M vuelos** (enero a mayo de 2026) | Mirada una sola vez. |
| Modelo D (demora) | log-loss **0,362** contra 0,492 del baseline | **−26,5%** |
| Modelo C (cancelación) | log-loss **0,036** contra 0,066 | **−45,6%** |
| PR-AUC | D **0,69** (baseline 0,34) · C **0,53** (baseline 0,02) | |
| ROC-AUC | D **0,835** · C **0,939** | |
| Pseudo-R² | D **0,30** · C **0,47** | El itinerario: 0,05 y 0,02. |
| Alertas de demora (P ≥ 0,5) | **77%** de precisión, **47%** de cobertura | "De cada 10 alertas, casi 8 son reales." |
| Alertas de cancelación | 81% de precisión · el 10% más riesgoso concentra el **83%** de las cancelaciones | |
| Señal más fuerte | Avión que "debía salir y no salió" → **81%** demorados | Si ya aterrizó, 13%. |
| Demora heredada | **39%** de los minutos de demora viene del vuelo anterior | Causa `LateAircraftDelay` del BTS. |
| Anti-leakage | **27 tests** automáticos + auditoría de Gemini (5 hallazgos) | |
| Vuelo protagonista | **UA1812** DEN → SFO, 25/01/2026 13:35 | P(demora) 52% → salió 19 min tarde. |

---

## 3. El hilo de la presentación

42 diapositivas: 35 principales y 7 de anexo (el 2026-12-14 se fusionaron en Canva la hora, la congestión y el clima en la 13, y la partición con el baseline en la 19). Metáfora: **tablero de partidas del aeropuerto**; cada diapositiva es un "vuelo" con la etiqueta `AP1xx · SECCIÓN · ESTADO`. Los estados A TIEMPO, DEMORADO y CANCELADO son las tres clases del problema. Las etiquetas `AP1xx` quedaron con saltos (AP112 → AP115 y AP120 → AP122) por las fusiones: es solo estético.

**Reparto para 15 minutos** (detalle en `presentacion/guion_oral.md`): Problema ~1:50 · Datos ~1:05 · EDA ~2:15 · **Modelo ~4:40** (es el bloque más importante) · Resultados ~2:50 · Cierre ~0:30. Total 13:10, con 1:50 de margen.

| # | Diapositiva | Frase clave |
|---|---|---|
| 1 | Portada | "Este vuelo sale en dos horas. ¿Sale a horario? Al final les cuento qué pasó." |
| 2 | 1 de cada 5 | Uno de cada cinco vuelos sale demorado. |
| 3 | 1 de cada 70 | Uno de cada setenta se cancela. |
| 4 | «Cuando el avión no llega, ya es tarde» | Dos horas antes todavía se puede actuar. |
| 5 | Dos probabilidades | C y D, para el centro de operaciones. Juntas dan los tres estados. |
| 6 | En producción | Cada 15 minutos, una lista de vuelos ordenada por riesgo. |
| 7 | Cuatro fuentes | Vuelos, clima, aviones y avisos de tráfico: lo que el itinerario no sabe. |
| 8 | Recorte | 30 aeropuertos, 65% del tráfico, 19 M vuelos. |
| 9 | La regla | Todo lo que usa el modelo ocurrió antes del corte. 27 tests lo verifican. |
| 10–15 | EDA | Ver §8: herencia, avión que llega, atraso, hora + congestión + clima (la 13, con tres gráficos), avisos, tormentas. |
| 16 | Separador MODELO | |
| 17 | Dos modelos encadenados | C sobre todos los vuelos; D sobre los que salen. |
| 18 | Métrica | Log-loss, porque las probabilidades se usan para decidir. Accuracy engaña. |
| 19 | Partición y baseline | Validación en el tiempo; la prueba se mira una sola vez. El itinerario casi no sabe nada (pseudo-R² 0,06). |
| 20 | «Un modelo demasiado bueno es una alarma» | Lo difícil fue no hacer trampa sin querer. |
| 21–22 | Las trampas | Cadenas inconsistentes y otras cuatro, corregidas. |
| 23 | Ablación | La información le gana al algoritmo. |
| 24 | GO/NO-GO | Cada fuente tuvo que ganarse su lugar. |
| 25 | Algoritmos | Los árboles le ganan a la logística. |
| 26 | TabPFN | Con un tercio de los datos le gana a LightGBM. |
| 27 | Modelo final | Elegido en validación. |
| 28 | Prueba | −26% y −46%, con intervalos de confianza que no tocan el cero. |
| 29 | Calibración | D casi perfecta; C subestima. |
| 30 | Negocio | De cada 10 alertas de demora, casi 8 son reales. |
| 31 | Enero de 2026 | Rinde más cuando más importa. |
| 32 | SHAP | El avión en D, la congestión en C. |
| 33 | Vuelo protagonista | Alerta de demora → salió 19 minutos tarde. |
| 34 | Límites y mejoras | Lo que el modelo no puede saber. |
| 35 | Conclusiones | Las tres frases de §1. |
| 36–42 | Anexo A1–A6 | Features, experimentos, pseudo-R², auditoría, reproducibilidad, aeropuertos. |

---

## 4. El problema y el caso de negocio

### Quién usa el modelo y qué decide

El **centro de operaciones** de una aerolínea (en inglés, *Operations Control Center*). Con las dos probabilidades, dos horas antes de cada salida puede:

- reasignar gates (puertas de embarque) y tripulaciones;
- preparar un avión de reserva;
- avisar al pasajero antes de que salga hacia el aeropuerto.

### Por qué 2 horas: la decisión central del diseño

Es un equilibrio entre **información** y **margen para actuar**:

| Horizonte | Información disponible | Margen para actuar |
|---|---|---|
| 24 horas antes | Casi solo el itinerario | Mucho |
| **2 horas antes** | **El avión que va a hacer el vuelo ya está en movimiento** (o demorado en otro aeropuerto) | **Suficiente** |
| 30 minutos antes | Mucha | Casi ninguno |

A las 2 horas ya se sabe dónde está el avión, y eso pesa mucho: en la mitad de los vuelos demorados hay demora por avión que llega tarde (`LateAircraftDelay > 0`).

### Por qué dos modelos (C y D)

El caso pide que **cancelación y demora sean distinguibles**: no es lo mismo avisar "tu vuelo sale 40 minutos tarde" que "tu vuelo se cancela".

- **Modelo C:** P(se cancela). Corre sobre **todos** los vuelos.
- **Modelo D:** P(demora ≥ 15 min | sale). Corre solo sobre los vuelos **que salen** (la demora de salida no existe para un vuelo cancelado).

Se combinan con la regla de la cadena de la probabilidad:

```
P(cancelado) = C
P(demorado)  = (1 − C) · D
P(a tiempo)  = (1 − C) · (1 − D)
```

Las tres suman 1. **Ejemplo con el vuelo protagonista:** C = 0,001 y D = 0,518 → P(demorado) = 0,999 · 0,518 = 51,7%; P(a tiempo) = 48,1%.

**Por qué 15 minutos:** es la definición estándar de puntualidad del BTS (la columna `DepDel15` usa ese umbral).

### Cómo funcionaría en producción (diapositiva 6)

Cada 15 minutos, para los vuelos que salen en 2 horas: estado de la red (vuelos, METAR, avisos de la FAA) → features → modelos C y D → alertas ordenadas por riesgo. Se entrena con 2022–2025 y se reentrena periódicamente. TabPFN corre por API y LightGBM queda como respaldo local.

---

## 5. Los datos

### Las cuatro fuentes

| Fuente | Qué aporta | Volumen |
|---|---|---|
| **BTS On-Time Performance** | Vuelos, demoras, cancelaciones y matrícula de cada avión | 30,5 M vuelos (todo el país) |
| **METAR** (archivo del IEM) | Clima horario por aeropuerto | 7,6 M reportes, 161 estaciones |
| **Registro de aviones de la FAA** | Edad, modelo y asientos de cada avión | 537 mil aviones (vigentes y dados de baja) |
| **Avisos de la FAA** (ATCSCC) | Ground Stops y Ground Delay Programs | 43 mil avisos, obtenidos con *scraping* propio de la lista diaria |

### El recorte

- **30 aeropuertos de origen** con más salidas, elegidos con **2022–2024** (años de entrenamiento, para no usar información del futuro). Concentran el **65% del tráfico**.
- **Período:** enero de 2022 a mayo de 2026 (53 meses). **19,8 M vuelos** a predecir.
- **La cadena de cada avión usa los vuelos de todo el país**, no solo los del recorte. Si tu avión viene de un aeropuerto chico, igual se sabe dónde está.

> Si te preguntan por qué los datos terminan en mayo de 2026: se bajaron de un espejo en Hugging Face (`rwcitek/bts`) con los mismos archivos mensuales del BTS, porque el sitio del BTS estaba caído al momento de la descarga. El espejo llega hasta mayo de 2026.

### Los targets

| Target | Definición | Tasa |
|---|---|---|
| C: `objetivo_cancelado` | `Cancelled = 1` | ≈ 1,3–1,5% |
| D: `objetivo_demorado` | `DepDelay ≥ 15` entre los que salen | ≈ 21% |

- Los **vuelos desviados** cuentan como vuelos que salieron, con su demora de salida.
- Los targets se construyen desde `Cancelled` y `DepDelay`, no desde `DepDel15`, porque `DepDel15` viene vacío en el 96% de los cancelados.

### Exclusiones (y por qué)

| Se excluye | Por qué |
|---|---|
| Vuelos **sin matrícula** | El BTS solo deja la matrícula vacía en vuelos cancelados: el 100% de estos vuelos se cancela. Dejarlos sería regalarle el target al modelo. |
| **Cadenas del avión inconsistentes** | El tramo previo del avión no termina en nuestro aeropuerto o llega después de nuestra salida. Son el 3–4% de los vuelos, pero el 31–40% de las cancelaciones. El BTS registra el avión que **terminó volando**, no el planificado: el cambio de avión aparece después de ocurrido. Ver §6. |
| Salidas con **más de 1 hora de adelanto** | Son errores de datos. |

### Detalles técnicos que pueden preguntarte

- Los horarios del BTS vienen en **hora local**, en formato `hhmm` y con el valor `2400` (medianoche). Se convierten a **UTC** con la zona horaria de cada aeropuerto antes de comparar cualquier horario. Si no, un vuelo de Nueva York y uno de Los Ángeles se comparan mal (3 horas de diferencia).
- Se trabajó con **polars** y archivos **parquet** por el volumen (≈ 20 M filas, 74 columnas).

---

## 6. La regla de oro: el corte a T − 2 h y el *leakage*

### Qué es el *leakage* (fuga de información)

Es usar, al entrenar o evaluar, información que **no estaría disponible en el momento de predecir**. El modelo parece excelente en los datos históricos y falla en la realidad. En este proyecto es el riesgo número uno, porque el BTS trae todo lo que pasó después: demora real, causas, cancelaciones.

### La regla

```
──── 11:35 CORTE (T) ──────────── 13:35 SALIDA PROGRAMADA ────
   todo lo que usa el modelo         nada de esto entra
   ocurrió ANTES de T
```

**T = salida programada (en UTC) − 2 horas.** Una feature solo puede depender de eventos ocurridos **antes de T**.

### Cómo se garantiza (cinco capas)

1. **27 tests automáticos** (`tests/`):
   - **Perturbación:** si se cambia cualquier evento posterior a T, las features del vuelo no cambian.
   - **Corte exacto:** con casos sintéticos justo antes y justo después de T, solo entran los anteriores.
   - **Prohibidas:** ninguna columna del "después" (demora real, causas, `TaxiOut`, `WheelsOff`, etc.) llega al modelo.
2. **Comparaciones estrictas:** los cruces por tiempo usan T menos un microsegundo, así un evento exactamente en T no entra. El METAR se exige 5 minutos antes del corte, porque se publica unos minutos después de observarse.
3. **Nunca se usa la marca de cancelado de otros vuelos**, porque el BTS no dice **cuándo** se decidió la cancelación. En su lugar se usa "debía salir hace X minutos y no salió", que sí se conoce en el corte.
4. **Auditoría independiente:** Gemini (otro laboratorio de IA) revisó el código por separado. Encontró 5 problemas, todos corregidos.
5. **La prueba se mira una sola vez:** si se mira varias veces para decidir, deja de ser una prueba y se vuelve una validación más.

### Las cinco trampas (diapositivas 21 y 22)

| Trampa | Por qué filtraba información | Corrección |
|---|---|---|
| **Cadenas del avión inconsistentes** (la más grande) | Un cambio de avión hecho después del corte queda registrado en el BTS como si fuera el plan. Es una huella de la disrupción. | Se excluyen del modelado. Limitación declarada. |
| Matrícula vacía | Solo pasa en cancelados → 100% de cancelación | Vuelos excluidos. |
| Marca de cancelado de otros vuelos | No se sabe cuándo se decidió | Se reemplaza por "debía salir y no salió". |
| Tramos posteriores del avión (`tramos_del_dia`) | Contaba tramos del día que ocurren **después** del corte; si se cancelan, el conteo baja | Feature eliminada. |
| Tasas históricas que veían su propio target | La tasa de cada fila incluía su propia respuesta | *Target encoding* fuera de pliegue (5 pliegues). |

### Los 5 hallazgos de Gemini (anexo A4)

| # | Gravedad | Hallazgo | Corrección |
|---|---|---|---|
| 1 | Crítico | `tramos_del_dia` contaba tramos posteriores al corte | Eliminada |
| 2 | Crítico | Tasas históricas calculadas con el propio target | *Target encoding* fuera de pliegue |
| 3 | Menor | `salida_real` miraba la marca de cancelado | Se calcula sin ella |
| 4 | Menor | Empates en el corte, retraso del METAR, salidas muy adelantadas | Corte estricto, METAR 5 min antes, se descartan |
| 5 | Menor | Catálogos globales (modelos de avión, registro FAA actual) | Sin efecto sobre el target; documentado |

---

## 7. Las features, por bloque

Todas se calculan con corte a T − 2 h. Detalle en el anexo A1.

| Bloque | Qué contiene | Intuición |
|---|---|---|
| **Históricas** | Tasa histórica suavizada por aerolínea × origen × hora × mes, por ruta y por aerolínea × origen | Lo que "suele pasar". Es *target encoding* fuera de pliegue. |
| **Programación** | Aerolínea, origen, destino, hora, minuto del día, día de la semana, mes, día del año, distancia, duración, vuelos programados a la misma hora, días al feriado | Lo que dice el itinerario. |
| **Avión que llega** | Estado del tramo previo, atraso conocido, margen programado, holgura restante, número de tramo del día | **Dónde está tu avión.** La señal más fuerte. |
| **Congestión** | En origen y destino (ventana de 2 h): salidas, demora media, % demorados, programados, **pendientes**. Aerolínea hoy (ventana de 3 h): salidas, demora media, % demorados | Qué tan trabado está el sistema. |
| **Clima** | Último METAR en origen y destino: temperatura, viento, ráfagas, visibilidad, precipitación, techo de nubes, tormenta, nieve, congelante, lluvia, niebla | Clima **observado**, no pronóstico. |
| **Registro FAA** | Edad del avión, asientos, modelo | Dato estático. Casi no aporta. |
| **Avisos FAA** | Cantidad de avisos de Ground Stop, GDP y de cancelación de programas en las 6 h previas, en origen y destino | Restricciones de tráfico anunciadas. |

### El bloque estrella: los cinco estados del avión que llega

En el corte, el tramo anterior del mismo avión (misma matrícula) puede estar en uno de estos estados:

| Estado (`previo_estado`) | Qué significa | % demorados | % cancelados |
|---|---|---|---|
| **Debía salir y no salió** (`demorado_en_tierra`) | Su salida programada ya pasó y sigue en tierra | **80,7%** | **10,5%** |
| Todavía no le toca salir (`por_salir`) | Su salida programada es posterior al corte | 35,5% | 1,4% |
| Primer vuelo del día (`sin_previo`) | No hay tramo previo cercano | 26,7% | 1,6% |
| En vuelo (`en_vuelo`) | Salió y todavía no aterrizó | 20,0% | 0,4% |
| Ya aterrizó (`aterrizo`) | Ya está en tierra | 12,6% | 0,5% |

- **Atraso conocido** (`previo_atraso_conocido`): la mejor medida del atraso del avión que se tiene en el corte. Si aterrizó, su demora de llegada; si está en vuelo, su demora de salida; si debía salir y no salió, los minutos que lleva sin salir (es una **cota inferior**: el atraso real será igual o mayor).
- **Margen programado:** minutos entre la llegada programada del tramo previo y nuestra salida.
- **Holgura restante** = margen programado − atraso conocido. Cuánto colchón le queda al avión.

### Pendientes (congestión)

`pendientes_2h` = vuelos programados para salir en las 2 h previas al corte − vuelos que efectivamente salieron. Es una aproximación de "vuelos trabados" en el aeropuerto.

---

## 8. EDA: lo que muestran los datos

Cifras sobre los vuelos de los 30 aeropuertos, 2022-01 a 2026-05, sin cadenas inconsistentes.

| # | Hallazgo | Número | Qué le dice al modelo |
|---|---|---|---|
| 10 | La demora se hereda | **39%** de los minutos de demora es "avión que llega tarde" (aerolínea 36%, sistema aéreo 19%, clima extremo 5%) | Hay que seguir al avión. Las causas solo se usan en el EDA: se conocen después del vuelo. |
| 11 | Dónde está el avión | "Debía salir y no salió" → **81%** demorados; "ya aterrizó" → 13% | Es la señal más fuerte del proyecto. |
| 12 | Cuánto atraso trae | Con 45–90 min de atraso, **58%** sale demorado; con más de 180 min, baja a 39% | **No lineal:** con mucho atraso la aerolínea cambia de avión o cancela. Por eso ganan los árboles. |
| 13 | La hora del día | **8%** de demoras a las 6 h; **31%** a las 19 h | La demora se contagia a lo largo del día. |
| 13 | Congestión | Más de 20 vuelos pendientes en el origen → **64%** demorados | El sistema trabado arrastra a todos. |
| 13 | Clima | Tormenta en el origen → **61%** demorados y **6%** cancelados (con nieve, 7% cancelados) | Señal fuerte pero poco frecuente; pesa más en cancelaciones. |
| 14 | Avisos de la FAA | Con Ground Stop o GDP → **48%** demorados; sin aviso, 19% | El itinerario no tiene esta información. |
| 15 | Las cancelaciones llegan juntas | El **5%** de los días concentra el **33%** de las cancelaciones. Peor día: **25/01/2026, 34%** cancelados | Ese día está en la prueba: el modelo se evaluó en condiciones extremas. |

Otros datos útiles: el aeropuerto con menos demora es SLC (15%) y el de más, BWI (28%). El peor mes de cancelaciones fue enero de 2022 (3,0%).

---

## 9. El modelado

### 9.1 Partición en el tiempo (*walk-forward*)

```
Pliegue 1:  entrena 2022–2023        → valida 2024
Pliegue 2:  entrena 2022–2024        → valida 2025
Final:      entrena 2022–2025        → PRUEBA enero–mayo 2026 (una sola mirada)
```

- Se respeta el tiempo: **nunca se entrena con el futuro**.
- Dos pliegues para elegir, así una decisión no depende de un solo año.
- Para elegir se usaron **muestras** (por ejemplo, 1,5 M vuelos de entrenamiento), tomadas por *hash* para que sean reproducibles.

### 9.2 La métrica

- **Principal: log-loss.** Las probabilidades se usan para decidir y para combinarse (C y D), así que tienen que ser buenas como probabilidades, no solo ordenar bien.
- **Secundarias:** PR-AUC (el positivo es minoritario), ROC-AUC, Brier, calibración y pseudo-R² de McFadden.
- **De negocio:** precisión y cobertura de las alertas.
- **Por qué no accuracy:** en cancelaciones, decir "nunca se cancela nada" da **99,2% de accuracy** (validación 2025) sin predecir nada.

Detalle de cada métrica en §13.

### 9.3 El baseline

**Tasa histórica por aerolínea × origen × hora × mes**, usada como probabilidad. Es lo que la aerolínea sabe con solo mirar el itinerario. Su pseudo-R² es **≈ 0,05–0,06 en D** y **≈ 0,02 en C**: el itinerario casi no sabe nada. **Lo que importa es lo que pasa ese día.**

### 9.4 Ablación: cuánto vale cada fuente

**Ablación** = agregar los bloques de features de a uno, con el algoritmo fijo (LightGBM), y medir cuánto mejora cada uno. Log-loss en validación 2024 / 2025:

**Modelo D (demora):**

| Paso | 2024 | 2025 | Veredicto |
|---|---|---|---|
| Baseline | 0,4806 | 0,4931 | — |
| + Programación | 0,4778 | 0,4899 | GO |
| **+ Avión que llega** | **0,3747** | **0,3835** | **GO (el salto: −22%)** |
| + Congestión | 0,3592 | 0,3689 | GO |
| + Clima | 0,3565 | 0,3661 | GO |
| + Registro FAA | 0,3558 | 0,3660 | GO (justo: 0,105%) |
| + Avisos FAA | 0,3524 | 0,3607 | GO |

**Modelo C (cancelación):**

| Paso | 2024 | 2025 | Veredicto |
|---|---|---|---|
| Baseline | 0,0404 | 0,0457 | — |
| LightGBM con históricas | 0,0404 | 0,0450 | — |
| + Programación | 0,0421 | 0,0455 | NO-GO sola (empeora 2024) |
| **+ Avión que llega** | **0,0317** | **0,0375** | **GO (el salto: −21%)** |
| + Congestión | 0,0260 | 0,0324 | GO |
| + Clima | 0,0252 | 0,0319 | GO |
| + Registro FAA | 0,0254 | 0,0322 | **NO-GO** (empeora los dos años) |
| + Avisos FAA | 0,0250 | 0,0316 | GO |

**Mensaje:** la información le gana al algoritmo. El salto lo da "avión que llega", no un modelo más sofisticado.

### 9.5 El criterio GO/NO-GO (fijado antes de correr)

Un experimento es **GO** si:

1. mejora la log-loss **en los dos pliegues** (2024 y 2025), y
2. la mejora relativa media es **≥ 0,1%**.

Entre candidatos a menos de 0,1%, gana el más simple. Se aplica por separado a C y a D.

**Selección hacia atrás en C** (sacar bloques de a uno desde el modelo completo):

| Conjunto | 2024 | 2025 | Lectura |
|---|---|---|---|
| 7 bloques | 0,02504 | 0,03162 | — |
| Sin registro FAA | 0,02514 | 0,03149 | Agregarlo no mejora los dos años → **queda afuera** |
| Sin registro FAA ni programación | 0,02562 | 0,03156 | Sacar programación empeora los dos años → **queda adentro** |

Programación es NO-GO sola, pero aporta cuando se combina con los otros bloques (interacción).

### 9.6 Los algoritmos

Mismas features, log-loss en validación (2024 / 2025):

| Algoritmo | D | C |
|---|---|---|
| Regresión logística | 0,4140 / 0,4220 | 0,02739 / 0,03294 |
| LightGBM | 0,3524 / 0,3607 | 0,02514 / 0,03149 |
| CatBoost | 0,3514 / 0,3590 | 0,02477 / 0,03072 |
| Promedio LightGBM + CatBoost | 0,3506 / 0,3586 | 0,02423 / 0,03052 |

- Los árboles le ganan a la logística (~15% en D, ~6% en C): las relaciones son **no lineales** e interactúan.
- Entre árboles, en D las diferencias son menores al 1%. En C, CatBoost y el promedio mejoran ~2–3%.

### 9.7 TabPFN contra LightGBM

Log-loss sobre los **mismos 500 mil vuelos de validación**:

| | TabPFN (contexto 500 mil) | LightGBM (500 mil) | LightGBM (1,5 M) |
|---|---|---|---|
| D 2024 | **0,3508** | 0,3563 | 0,3532 |
| D 2025 | **0,3572** | 0,3629 | 0,3600 |
| C 2024 | **0,0231** | 0,0255 | 0,0245 |
| C 2025 | **0,0306** | 0,0327 | 0,0320 |

- Contra LightGBM con el triple de datos: **−0,7% en D y −5% en C**, en los dos años → **GO**.
- **Promediar TabPFN con LightGBM:** en C mejora 0,4% en promedio → GO. En D mejora 0,08% y 0,09% → **NO-GO** (debajo del umbral de 0,1%).

### 9.8 Ajuste de hiperparámetros y curva de aprendizaje

- **Hiperparámetros:** cambian poco (±0,2% en D, ±1% en C). Se probó solo en el pliegue 2025, así que no podía pasar el criterio GO (exige los dos pliegues): el modelo final usa la configuración base.
- **Curva de aprendizaje:** pasar de 0,5 M a 4 M vuelos mejora 1,3% en D y 4,5% en C. **Más datos ayudan más que ajustar.** Por eso el LightGBM final se entrena con 4 M.

### 9.9 El modelo final

| Modelo | Qué es | Features |
|---|---|---|
| **D** | **TabPFN-4** solo (contexto de 500 mil vuelos) | Los 7 bloques |
| **C** | **Promedio de TabPFN-4** (contexto 500 mil) **y LightGBM** (4 M vuelos) | 6 bloques (sin registro FAA) |

Entrenado con 2022–2025. Los LightGBM con 4 M vuelos (uno para C y otro para D) quedan como **respaldo local** y se usan para SHAP.

---

## 10. Resultados en la prueba (enero a mayo de 2026, una sola mirada)

### 10.1 La tabla principal

| | Baseline | Modelo final | Mejora |
|---|---|---|---|
| **D** log-loss | 0,4921 | **0,3617** | **−26,5%** |
| D PR-AUC / ROC-AUC | 0,342 / 0,661 | **0,694 / 0,835** | |
| **C** log-loss | 0,0664 | **0,0361** | **−45,6%** |
| C PR-AUC / ROC-AUC | 0,024 / 0,687 | **0,528 / 0,939** | |

1.780.533 vuelos para C; 1.758.008 que salieron, para D. Tasas observadas: D 21,45%, C 1,27%.

**Cómo leerla:**

- Los números de log-loss de C y D **no se comparan entre sí**: dependen de la tasa base. Para comparar se usa el pseudo-R² (D 0,30, C 0,47).
- PR-AUC de C: 0,53 contra una tasa base de 0,013 → **42 veces** mejor que el azar.
- Los resultados en la prueba son parecidos a los de validación (D: 0,357 en 2025, 0,362 en la prueba): **no hubo sobreajuste a la validación**.

### 10.2 ¿La mejora es real? Intervalo de confianza

Diferencia de log-loss (modelo − baseline), IC95 con *bootstrap* **por días** (300 repeticiones):

- D: [−0,137; −0,124]
- C: [−0,045; −0,019]

**Ninguno toca el cero:** la mejora no es suerte. Se remuestrean **días** y no vuelos porque los vuelos de un mismo día no son independientes (una tormenta afecta a miles a la vez). Remuestrear vuelos daría intervalos falsamente angostos.

### 10.3 Calibración

| | Predicho medio | Observado | Lectura |
|---|---|---|---|
| D | 21,9% | 21,5% | **Casi perfecta** |
| C | 1,05% | 1,27% | **Subestima** (decil más riesgoso: 8,6% predicho contra 10,4% real) |

**Por qué C subestima:** 2026 tuvo más cancelaciones que 2025. **No se recalibra con la prueba**, porque eso sería *leakage*. Queda como limitación y mejora: recalibrar con los meses recientes.

### 10.4 Métricas de negocio (reglas fijadas antes de mirar la prueba)

| | Alerta si P ≥ 0,5 | El 10% más riesgoso |
|---|---|---|
| **D** | Se alerta el 13% de los vuelos · **precisión 77%** · **cobertura 47%** | Concentra el 39% de las demoras (tasa 84% contra 21%) |
| **C** | Se alerta el 0,5% · **precisión 81%** · cobertura 30% | Concentra el **83%** de las cancelaciones (tasa 10,4% contra 1,3%) |

- **Precisión:** de los vuelos alertados, cuántos realmente se demoraron.
- **Cobertura:** de los vuelos que se demoraron, cuántos fueron alertados.
- **Accuracy con su piso trivial:** D 85,6% (piso 78,5%); C 99,0% (piso 98,7%). Balanced accuracy: D 71,6%, C 65,1%.

### 10.5 Mes por mes (la prueba de estrés)

| Mes de 2026 | Mejora en D | Mejora en C | Tasa de cancelación |
|---|---|---|---|
| Enero (tormenta) | 26% | **58%** | 2,4% |
| Febrero | 25% | 54% | 1,2% |
| Marzo | 28% | 40% | 1,8% |
| Abril | 27% | 27% | 0,5% |
| Mayo | 26% | 27% | 0,6% |

**Mensaje:** en cancelaciones rinde más cuando más importa (en las tormentas hay más señal: congestión, clima, avisos). En demoras es estable todos los meses.

### 10.6 Qué mira el modelo (SHAP por bloque)

| Bloque | D | C |
|---|---|---|
| Avión que llega | **37%** | 15% |
| Congestión | 18% | **31%** |
| Programación | 17% | 20% |
| Históricas | 11% | 18% |
| Clima | 8% | 14% |
| Avisos FAA | 4% | 2% |
| Registro FAA | 4% | — |

- **D mira el avión; C mira la congestión.** Tiene sentido: la demora se hereda del avión, la cancelación responde al estado del sistema.
- SHAP se calculó con el **LightGBM de respaldo** como *proxy* (aproximación), sobre 20 mil vuelos de la prueba. TabPFN por API no admite el método de SHAP para árboles, y el LightGBM usa las mismas features con un rendimiento casi igual (D: 0,3628 contra 0,3617).

### 10.7 El vuelo protagonista: UA1812

**Cómo se eligió (regla fija, "a ciegas"):** al azar, con semilla fija, entre los vuelos de la tarde (12 a 18 h) del **peor día de la prueba** (25/01/2026) desde los 5 aeropuertos más grandes. Se eligió **sin mirar la predicción ni el resultado**, y se iba a mostrar aunque el modelo fallara.

| Momento | Qué pasaba |
|---|---|
| **Corte (11:35)** | Su avión (N34460) había aterrizado la noche anterior. Denver con 59 vuelos trabados. Sin nieve. Sin avisos de la FAA. |
| **Predicción** | P(cancela) 0,1% · P(demora \| sale) **51,8%** → alerta de demora (≥ 0,5) |
| **Qué pasó** | Salió **19 minutos tarde**: demorado, como anticipó el modelo. |

Nota honesta: el 51,8% está muy cerca del umbral. El modelo no "sabía" que se demoraba: decía que era casi una moneda al aire, más riesgoso que un vuelo típico (21%) por la congestión de Denver ese día.

### 10.8 Límites y mejoras (diapositiva 34)

**Lo que el modelo no puede saber:**

- Lo que pasa **en las 2 horas** siguientes: fallas mecánicas, esperas en pista.
- **El avión planificado:** el BTS registra el que voló.
- **Cuándo se decidió una cancelación.** Parte del acierto de C podría ser "predecir lo que la aerolínea ya había decidido".
- **El pronóstico del clima:** se usa el clima observado.
- Que 2026 iba a tener más cancelaciones (por eso C subestima).

**Mejoras:**

- Pronóstico TAF y datos de tripulación.
- Horizonte variable: 4 h, 1 h, 30 min.
- Recalibrar C con los meses recientes.
- CatBoost como respaldo (≈ 3% mejor en C).
- Más contexto para TabPFN (se usaron 500 mil de ≈ 17 M vuelos disponibles).

---

## 11. Preguntas difíciles (y cómo responderlas)

**1. ¿Por qué dos modelos y no uno multiclase (a tiempo / demorado / cancelado)?**
Porque el caso pide distinguir cancelación de demora, y son problemas distintos: poblaciones distintas (la demora de salida solo existe si el vuelo sale), tasas muy distintas (1% contra 21%) y señales distintas (SHAP: el avión en D, la congestión en C). Dos modelos permiten elegir features por separado (C quedó sin el registro FAA). La regla de la cadena devuelve las tres probabilidades de forma coherente. Un multiclase también sería válido; la contra es que obliga a usar las mismas features y el mismo algoritmo para los dos problemas.

**2. ¿Por qué log-loss y no accuracy o F1?**
Porque se usan **probabilidades** para decidir y combinar. La log-loss premia probabilidades bien calibradas y castiga la confianza equivocada. Accuracy engaña con clases desbalanceadas: "nunca se cancela" da 99,2%. F1 depende de un umbral; la log-loss evalúa la probabilidad completa.

**3. ¿Cómo sabes que no hay *leakage*?**
Cinco capas: la regla de corte en el código, 27 tests automáticos (perturbación, corte exacto, columnas prohibidas), auditoría independiente de Gemini (5 hallazgos, todos corregidos), la prueba mirada una sola vez, y resultados de la prueba parecidos a los de validación. Un modelo con *leakage* suele dar resultados "demasiado buenos" que después se caen.

**4. Excluir las cadenas inconsistentes, ¿no infla el resultado de C?**
Sí, hay que reconocerlo. Esos vuelos son el 3–4% del total y el 31–40% de las cancelaciones, y la métrica de C se mide sin ellos. Se excluyen porque, en los datos públicos, el cambio de avión aparece registrado como si fuera el plan: usarlos sería *leakage*. En producción la aerolínea conoce el avión **planificado** en el corte, así que el modelo se aplicaría a todos los vuelos. Lo que no se puede medir con datos públicos es su rendimiento en esos vuelos. Está declarado como limitación.

**5. Dijiste "1 de cada 70 se cancela", pero en la prueba la tasa es 1,27%. ¿Por qué?**
El 1 de cada 70 (1,46%) es sobre todos los vuelos de los 30 aeropuertos en todo el período. La prueba es enero a mayo de 2026 y excluye las cadenas inconsistentes y los vuelos sin matrícula, que concentran muchas cancelaciones.

**6. ¿Por qué el baseline es la tasa histórica? ¿No es demasiado fácil de ganar?**
Es lo que la aerolínea ya sabe con el itinerario: es la comparación de negocio relevante. Además hay referencias más fuertes: la regresión logística con todas las features y LightGBM. TabPFN le gana a todos.

**7. ¿Por qué *walk-forward* y no validación cruzada aleatoria (*k-fold*)?**
Porque es una serie temporal. Un *k-fold* aleatorio entrena con el futuro y mezcla vuelos del mismo día (correlacionados) entre entrenamiento y validación: daría resultados optimistas que no se repiten en producción.

**8. ¿Cómo manejaste el desbalance (1% de cancelaciones)?**
Sin sobremuestreo ni SMOTE ni pesos de clase, a propósito: esas técnicas distorsionan las probabilidades (dejan de estar calibradas). El desbalance se maneja en la **evaluación**: log-loss, PR-AUC y pseudo-R² en vez de accuracy.

**9. ¿Por qué TabPFN si depende de un servicio externo?**
Porque ganó en los dos pliegues con un tercio de los datos. El riesgo está cubierto: las predicciones son deterministas (dos corridas idénticas), la versión está documentada (v4, 4 estimadores) y hay un LightGBM local de respaldo que pierde muy poco (D: 0,3628 contra 0,3617). El costo existe: aplicar el modelo a la prueba consumió ≈ 17 M créditos de la API.

**10. ¿Por qué no usaste CatBoost en el modelo final, si le ganaba a LightGBM?**
LightGBM fue el caballo de batalla de la ablación por velocidad (CatBoost tarda ~10 min por ajuste). TabPFN le ganó a los dos en términos relativos (C: −4,8% contra LightGBM; el promedio LightGBM + CatBoost, −3,4%). El promedio TabPFN + CatBoost no se probó por tiempo y créditos: está en las mejoras.

**11. ¿Por qué el umbral de 0,5?**
Se fijó antes de mirar la prueba para no ajustarlo con ella. En producción el umbral depende de los costos: cuánto cuesta una falsa alarma contra una demora no anticipada. Por eso también se muestra el ranking (el 10% más riesgoso), que no depende del umbral.

**12. C subestima. ¿No es un problema?**
Para usar la probabilidad en valor absoluto, sí. Para ordenar vuelos por riesgo, no: ROC-AUC 0,94 y el 10% más riesgoso concentra el 83% de las cancelaciones. La causa es un cambio de nivel (2026 tuvo más cancelaciones que 2025). La solución es recalibrar con meses recientes, algo natural si se reentrena periódicamente. No se hizo con la prueba porque sería *leakage*.

**13. ¿Parte del acierto de C no es predecir lo que la aerolínea ya decidió?**
Es un riesgo real y está en las limitaciones. Para reducirlo, nunca se usa la marca de cancelado de otros vuelos (no se sabe cuándo se decidió). Aun así, las aerolíneas a veces cancelan con anticipación antes de una tormenta, y la congestión o los avisos pueden reflejar ese modo de cancelación.

**14. ¿Por qué el clima observado y no el pronóstico?**
El METAR observado está disponible en el corte, así que es válido. El pronóstico histórico (TAF) no estaba en el alcance por el plazo. Es la primera mejora de la lista.

**15. ¿Por qué con mucho atraso la tasa de demora baja (58% → 39%)?**
Porque con más de 2–3 horas de atraso la aerolínea cambia de avión o cancela. Es una relación no lineal, y por eso los árboles le ganan a la logística.

**16. ¿El 39% de minutos heredados es causal?**
Es la atribución de causas que reporta el propio BTS (`LateAircraftDelay`). Se usa solo para el EDA, porque se conoce después del vuelo. El modelo en sí es predictivo, no causal: SHAP explica qué mira el modelo, no qué causa la demora.

**17. ¿Por qué se eligieron los 30 aeropuertos con 2022–2024?**
Porque son los años de entrenamiento. Elegirlos con 2025 o 2026 usaría información del futuro.

**18. ¿Hiciste selección de features?**
Sí, por **bloques**, no por variable: ablación hacia adelante y selección hacia atrás, con el criterio GO/NO-GO. Así cada fuente de datos tuvo que ganarse su lugar.

**19. ¿Cómo elegiste el vuelo protagonista? ¿No lo elegiste porque salió bien?**
Con una regla fija y a ciegas (ver §10.7), escrita en `src/vuelo_protagonista.py`. Se iba a mostrar aunque el modelo fallara.

**20. ¿Qué tan bueno es un pseudo-R² de 0,30?**
En problemas de clasificación con mucho azar, un pseudo-R² de McFadden entre 0,2 y 0,4 se considera un ajuste muy bueno (no se compara con el R² de una regresión lineal). El itinerario solo llega a 0,05.

**21. ¿Por qué el registro FAA casi no aporta?**
Porque es información estática (edad y modelo del avión). En un horizonte de 2 horas pesa mucho más el estado operativo: dónde está el avión y qué tan trabado está el sistema.

**22. ¿Qué harías distinto con más tiempo?**
Pronóstico TAF, datos de tripulación, horizonte variable, recalibración periódica de C, más contexto para TabPFN y probar el promedio TabPFN + CatBoost.

---

## 12. Los modelos, explicados

### Baseline: tasa histórica

**Qué es:** una tabla. Para cada combinación de aerolínea × aeropuerto de origen × hora × mes, la proporción de vuelos demorados (o cancelados) en los años de entrenamiento. Esa proporción se usa como probabilidad.
**Para qué:** es el punto de comparación de negocio: lo que la aerolínea sabe sin mirar nada del día.
**Suavizado:** un grupo con pocos vuelos se acerca a la tasa global, con la fórmula `(casos + 50 · tasa global) / (vuelos + 50)`. Así un grupo con 3 vuelos y 3 demoras no recibe un 100%.

### Regresión logística

**Qué es:** un modelo lineal para probabilidades. Combina las features con pesos y pasa el resultado por la función logística, que lo lleva al rango 0–1:

```
p = 1 / (1 + e^−(b0 + b1·x1 + b2·x2 + …))
```

**Cómo se usó:** imputación de faltantes por la mediana (con un indicador de faltante), estandarización de numéricas y *one-hot* de categóricas.
**Resultado:** la peor de las cuatro (en D, su log-loss es 18% más alta que la de LightGBM; dicho al revés, LightGBM es 15% mejor).
**Por qué pierde:** solo capta efectos lineales y no capta interacciones sin construirlas a mano. El efecto del atraso del avión sube y después baja: una recta no lo puede representar.

### Árbol de decisión (la pieza base)

Divide los datos con preguntas sucesivas ("¿el avión debía salir y no salió?", "¿hay más de 20 pendientes?") hasta llegar a grupos donde predice una tasa. Capta no linealidades e interacciones de forma natural. Un árbol solo es inestable; por eso se combinan muchos.

### *Gradient boosting* (la familia de LightGBM y CatBoost)

Construye **cientos o miles de árboles chicos en secuencia**. Cada árbol nuevo corrige los errores de los anteriores (técnicamente, se ajusta al gradiente de la función de pérdida, que aquí es la log-loss). La predicción final es la suma de todos los árboles. Es el estándar de la industria para datos tabulares.

**Parada temprana (*early stopping*):** se agregan árboles mientras mejore la log-loss en un conjunto aparte (el último 10% del entrenamiento, por fecha). Si en 100 árboles seguidos no mejora, se corta. Evita el sobreajuste sin tocar la validación.

### LightGBM

**Qué es:** la implementación de *gradient boosting* de Microsoft (2017). Rápida y eficiente en memoria.
**Lo que la distingue:**

- Agrupa los valores numéricos en **histogramas** para buscar cortes rápido.
- Crece los árboles **por hoja** (*leaf-wise*): siempre abre la hoja que más mejora la pérdida. `num_leaves` controla la complejidad.
- Maneja categóricas de forma nativa.

**Configuración usada:** tasa de aprendizaje 0,05, 127 hojas, mínimo 200 vuelos por hoja, 80% de columnas y filas por árbol, regularización L2 = 1, hasta 3.000 árboles con parada temprana.
**Rol en el proyecto:** el caballo de batalla de la ablación, la mitad del modelo C final, el respaldo local y la base de SHAP.

### CatBoost

**Qué es:** la implementación de *gradient boosting* de Yandex (2017).
**Lo que la distingue:**

- Trata muy bien las **categóricas de alta cardinalidad** (como la ruta) con estadísticas ordenadas del target (*ordered target statistics*), un *target encoding* que evita el *leakage* dentro del entrenamiento.
- Usa **árboles simétricos** (*oblivious trees*): la misma pregunta en todo un nivel del árbol. Son más estables.

**Resultado:** un poco mejor que LightGBM (−0,4% en D, −2% en C), pero más lento (~10 minutos por ajuste).

### Promedio (ensamble)

Promediar las probabilidades de dos modelos. Funciona cuando sus errores no son idénticos: los errores se compensan en parte. **El modelo C final es el promedio de TabPFN y LightGBM** (mejoró 0,4% en validación). En D, el promedio mejoró menos del 0,1% y quedó afuera por el criterio GO/NO-GO.

### TabPFN-4

**Qué es:** un **modelo fundacional para datos tabulares** de la empresa Prior Labs. TabPFN significa *Tabular Prior-data Fitted Network*. Es una red neuronal de tipo **transformer** (la misma arquitectura de los modelos de lenguaje) preentrenada con millones de **datasets sintéticos** generados al azar.
**Cómo funciona:** no se entrena con tus datos en el sentido clásico. Recibe la tabla de entrenamiento como **contexto** y predice las filas nuevas en una sola pasada. Es **aprendizaje en contexto** (*in-context learning*): parecido a cuando a un modelo de lenguaje se le dan ejemplos en el *prompt* y resuelve la tarea sin reentrenarse. Durante el preentrenamiento "aprendió a aprender" de tablas.
**Cómo se usó:**

- Por **API** (`tabpfn-client`), con un **contexto de 500 mil vuelos** (el límite práctico por costo).
- `n_estimators = 4`: promedia 4 pasadas con pequeñas variaciones de la entrada (un ensamble interno).
- `random_state = 0`: predicciones **deterministas** (verificado: dos corridas idénticas).
- La versión que resolvió el servidor fue **v4**; queda documentada.
- Consumo: ≈ 28,8 M de los 40 M créditos disponibles.

**Resultado:** con 500 mil vuelos le ganó a LightGBM entrenado con 1,5 M (−0,7% en D, −5% en C) en los dos pliegues.
**Contras:** depende de un servicio externo, tiene costo por uso y no admite SHAP de árboles. Por eso LightGBM queda como respaldo y como *proxy* para explicar.

---

## 13. Las métricas, explicadas

### Log-loss (pérdida logarítmica, entropía cruzada)

```
log-loss = −(1/N) · Σ [ y · ln(p) + (1 − y) · ln(1 − p) ]
```

`y` es lo que pasó (1 o 0) y `p` es la probabilidad predicha. **Menor es mejor.**

**Ejemplo:** el modelo dice 80% de demora.

- Si se demoró: pérdida = −ln(0,8) = **0,22** (poca).
- Si no se demoró: pérdida = −ln(0,2) = **1,61** (mucha).

Castiga fuerte la **confianza equivocada**. Es una *regla de puntuación propia*: se minimiza diciendo la probabilidad verdadera, así que premia la calibración.
**Ojo:** depende de la tasa base. Predecir siempre la tasa da 0,520 en D y 0,068 en C. Por eso no se comparan las log-loss de C y D entre sí.

### Pseudo-R² de McFadden

```
pseudo-R² = 1 − log-loss del modelo / log-loss de predecir siempre la tasa observada
```

Cuánta de la incertidumbre del problema explica el modelo. 0 = no sabe más que la tasa; 1 = perfecto. **D: 0,30 · C: 0,47 · itinerario: 0,05 y 0,02.**

### Mejora relativa

`(log-loss del baseline − log-loss del modelo) / log-loss del baseline`. D: 0,1304 / 0,4921 = 26,5%.

### Brier score

```
Brier = (1/N) · Σ (p − y)²
```

El error cuadrático medio de las probabilidades. Menor es mejor. D: 0,110 contra 0,159 del baseline.

### ROC-AUC

Probabilidad de que, tomando al azar un vuelo positivo y uno negativo, el modelo le dé más riesgo al positivo. 0,5 = azar; 1 = perfecto. **D: 0,835 · C: 0,939.** No se afecta por el desbalance, y por eso puede verse alto en C aunque la precisión sea moderada: hace falta mirar también PR-AUC.

### PR-AUC (*average precision*)

Área bajo la curva de precisión contra cobertura. Su valor de azar es la **tasa de positivos** (0,21 en D, 0,013 en C). **D: 0,694 · C: 0,528** (42 veces el azar). Es la métrica secundaria adecuada cuando el positivo es raro.

### Precisión, cobertura y compañía

Con un umbral (aquí, alerta si P ≥ 0,5):

| Métrica | Pregunta que responde | D | C |
|---|---|---|---|
| **Precisión** | De los alertados, ¿cuántos se demoraron? | 77,2% | 81,1% |
| **Cobertura** (*recall*, sensibilidad) | De los demorados, ¿cuántos alertamos? | 46,9% | 30,3% |
| **Accuracy** | ¿Qué proporción se clasificó bien? | 85,6% | 99,0% |
| **Piso trivial** | Accuracy de predecir siempre la clase mayoritaria | 78,5% | 98,7% |
| **Balanced accuracy** | Promedio de sensibilidad y especificidad | 71,6% | 65,1% |

**Especificidad:** de los que no se demoraron, cuántos no fueron alertados.

### El 10% más riesgoso (decil superior, *lift*)

Se ordenan los vuelos por probabilidad y se toma el 10% de arriba. En D concentra el 39% de las demoras (tasa 84%, **3,9 veces** la media); en C, el 83% de las cancelaciones (tasa 10,4%, **8 veces** la media). No depende del umbral.

### Calibración

Un modelo está calibrado si, entre los vuelos a los que les da 70%, efectivamente pasa el 70%. Se mira con una **curva de calibración** (predicho contra observado por grupos). Se corrige con métodos como **Platt** (una logística sobre las predicciones) o **isotónica** (una función escalonada creciente), siempre con datos que no sean la prueba.

### Intervalo de confianza por *bootstrap* por días

*Bootstrap* = remuestrear los datos con reposición muchas veces (aquí, 300) y recalcular la métrica cada vez; el IC95 sale de los percentiles 2,5 y 97,5. Se remuestrean **días enteros** porque los vuelos del mismo día están correlacionados.

---

## 14. Glosario

### 14.1 Siglas

| Sigla | Significado | En el proyecto |
|---|---|---|
| **BTS** | *Bureau of Transportation Statistics*, oficina de estadísticas del Departamento de Transporte de EE.UU. | Fuente de los vuelos (*Reporting Carrier On-Time Performance*). |
| **DOT** | *Department of Transportation*, Departamento de Transporte de EE.UU. | Del que depende el BTS. |
| **FAA** | *Federal Aviation Administration*, la autoridad de aviación civil de EE.UU. | Registro de aviones y avisos de tráfico. |
| **ATCSCC** | *Air Traffic Control System Command Center*, centro de comando del control de tráfico aéreo de la FAA | Publica los avisos de Ground Stop y GDP. |
| **GS** | *Ground Stop*: orden de retener en tierra los vuelos que van hacia un aeropuerto con problemas | Feature `avisos_ground_stop_6h`. |
| **GDP** | *Ground Delay Program*: programa que asigna demoras en origen a los vuelos que van hacia un aeropuerto con capacidad reducida | Feature `avisos_gdp_6h`. |
| **NAS** | *National Airspace System*, sistema nacional del espacio aéreo | Causa de demora "sistema aéreo" (congestión, control de tráfico, clima no extremo). |
| **METAR** | Reporte meteorológico de rutina de un aeródromo, por lo general horario | Clima observado en origen y destino. |
| **TAF** | *Terminal Aerodrome Forecast*, pronóstico meteorológico de aeródromo | No se usó: es una mejora. |
| **ASOS** | *Automated Surface Observing System*, estaciones meteorológicas automáticas de los aeropuertos | Generan los METAR. |
| **IEM** | *Iowa Environmental Mesonet* (Universidad Estatal de Iowa) | Archivo histórico de los METAR y zonas horarias. |
| **UTC** | Tiempo universal coordinado | Todos los horarios se pasan a UTC antes de comparar. |
| **IATA** | Asociación Internacional de Transporte Aéreo | Códigos de aeropuerto (DEN) y de aerolínea (UA). |
| **OTP** | *On-Time Performance*, puntualidad | Nombre de la base del BTS. |
| **EDA** | *Exploratory Data Analysis*, análisis exploratorio de datos | Sección de hallazgos. |
| **ML** | *Machine Learning*, aprendizaje automático | |
| **API** | *Application Programming Interface* | TabPFN se usa por API (en un servidor externo). |
| **HF** | Hugging Face, plataforma de modelos y datasets | Espejo del BTS (`rwcitek/bts`). |
| **GBDT** | *Gradient Boosted Decision Trees* | Familia de LightGBM y CatBoost. |
| **LGBM** | LightGBM | |
| **PFN** | *Prior-data Fitted Network* | La "PFN" de TabPFN. |
| **SHAP** | *SHapley Additive exPlanations* | Explicación del modelo por bloque. |
| **ROC** | *Receiver Operating Characteristic* | Curva de sensibilidad contra falsos positivos. |
| **AUC** | *Area Under the Curve*, área bajo la curva | ROC-AUC y PR-AUC. |
| **PR** | *Precision-Recall*, precisión y cobertura | PR-AUC. |
| **IC95** | Intervalo de confianza del 95% | Por *bootstrap* por días. |
| **SMOTE** | *Synthetic Minority Over-sampling Technique* | No se usó (distorsiona la calibración). |
| **OOF** | *Out-of-fold*, fuera de pliegue | *Target encoding* de las tasas históricas. |
| **DST** | *Daylight Saving Time*, horario de verano | Por eso la conversión a UTC se hace con la zona horaria de cada aeropuerto. |
| **T** / **T − 2 h** | El momento del corte: salida programada menos 2 horas | La regla de oro. |
| **C** / **D** | Modelo de cancelación / modelo de demora dado que sale | |
| **GO / NO-GO** | Veredicto de cada experimento según el criterio fijado antes | |

### 14.2 Términos de aviación

| Término | Definición |
|---|---|
| **Matrícula** (*tail number*) | Identificador único de cada avión. En EE.UU. empieza con N (por ejemplo, N34460). Permite seguir al avión de un vuelo al siguiente. |
| **Tramo** (*leg*) | Cada vuelo que hace un avión. Un avión hace varios tramos por día. |
| **Cadena del avión** | La secuencia de tramos de un mismo avión. El tramo previo es el que trae el avión a nuestro vuelo. |
| **Cambio de avión** (*aircraft swap*) | La aerolínea reemplaza el avión planificado por otro, en general ante una disrupción. |
| **Gate** | Puerta de embarque. |
| **Hub** | Aeropuerto central de una aerolínea, donde concentra conexiones (DEN para United, ATL para Delta). |
| **Centro de operaciones** | Equipo de la aerolínea que gestiona en tiempo real aviones, tripulaciones y disrupciones. El usuario del modelo. |
| **Demora de salida** (`DepDelay`) | Minutos entre la salida programada y la real (desde el gate). |
| **Desvío** (*diversion*) | El vuelo aterriza en un aeropuerto distinto del destino. Aquí cuenta como vuelo que salió. |
| **Techo de nubes** | Altura de la capa de nubes más baja que cubre más de la mitad del cielo. Techo bajo = baja visibilidad para aterrizar. |
| **Visibilidad** | Distancia horizontal visible, en millas. Menos de 3 millas complica las operaciones. |
| **Nudo** (*knot*) | Unidad de velocidad del viento: 1 nudo = 1,85 km/h. |
| **Fenómenos del METAR** | TS = tormenta, SN = nieve, RA = lluvia, FG = niebla, FZ = congelante (lluvia o llovizna que se congela). |
| **Códigos de cancelación del BTS** | A = aerolínea, B = clima, C = sistema aéreo (NAS), D = seguridad. Solo para el EDA. |

### 14.3 Términos de ML y estadística

| Término | Definición |
|---|---|
| **Target** (variable objetivo) | Lo que se quiere predecir: cancelado (C) o demorado (D). |
| **Feature** (variable explicativa) | Cada dato de entrada del modelo. |
| **Bloque de features** | Grupo de features que viene de la misma fuente o idea (por ejemplo, "avión que llega"). |
| **Leakage** (fuga de información) | Usar información que no estaría disponible al predecir. Ver §6. |
| **Baseline** | Modelo de referencia simple contra el que se mide la mejora. |
| **Ablación** | Agregar (o sacar) componentes de a uno para medir cuánto aporta cada uno. |
| **Selección hacia adelante / hacia atrás** | Agregar bloques de a uno / sacarlos de a uno desde el modelo completo. |
| **Pliegue** (*fold*) | Cada partición de entrenamiento y validación. |
| ***Walk-forward*** (ventana creciente) | Validación temporal: se entrena con el pasado y se valida en el período siguiente, y la ventana de entrenamiento crece. |
| **Validación** | Datos para elegir modelos y features. Se miran muchas veces. |
| **Prueba** (*test*) | Datos reservados para medir el modelo final **una sola vez**. |
| **Sobreajuste** (*overfitting*) | El modelo memoriza el entrenamiento y generaliza mal. |
| ***Target encoding*** | Reemplazar una categoría por la tasa del target en esa categoría. |
| ***Target encoding* fuera de pliegue** | Cada fila recibe una tasa calculada sin su propio pliegue (aquí, 5 pliegues por *hash*), para que no vea su propia respuesta. |
| **Suavizado bayesiano** | Acercar la tasa de un grupo chico a la tasa global (peso 50). |
| **Cardinalidad** | Cantidad de valores distintos de una categórica. La ruta tiene alta cardinalidad. |
| ***One-hot encoding*** | Convertir una categórica en columnas de 0 y 1, una por categoría. |
| **Imputación** | Completar valores faltantes (por ejemplo, con la mediana). |
| **Estandarización** | Llevar una variable a media 0 y desvío 1. |
| **Hiperparámetro** | Configuración del algoritmo que no se aprende de los datos (tasa de aprendizaje, cantidad de hojas). |
| **Tasa de aprendizaje** (*learning rate*) | Cuánto corrige cada árbol nuevo. Más baja = más árboles y, en general, algo mejor. |
| **Parada temprana** (*early stopping*) | Dejar de agregar árboles cuando no mejora en un conjunto aparte. |
| **Curva de aprendizaje** | Cómo mejora el modelo al aumentar los datos de entrenamiento. |
| **Ensamble** | Combinar varios modelos (aquí, promediar probabilidades). |
| **Modelo fundacional** | Modelo grande preentrenado con muchísimos datos que se usa para tareas nuevas sin entrenarlo desde cero. |
| **Aprendizaje en contexto** (*in-context learning*) | El modelo recibe ejemplos como entrada y predice sin cambiar sus pesos. |
| **Transformer** | Arquitectura de red neuronal basada en atención; la de los modelos de lenguaje y de TabPFN. |
| **Calibración** | Que las probabilidades coincidan con las frecuencias reales. |
| **Umbral** | Probabilidad a partir de la cual se dispara una alerta (aquí, 0,5). |
| **Desbalance de clases** | Una clase es mucho más rara que la otra (1% de cancelaciones). |
| ***Bootstrap*** | Remuestreo con reposición para estimar la incertidumbre de una métrica. |
| **Cota inferior / censura** | Un dato del que solo se sabe que es "al menos X" (el atraso de un avión que todavía no salió). |
| **Cambio de nivel** (*drift*) | La realidad cambia en el tiempo (2026 con más cancelaciones que 2025). |
| ***Proxy*** | Algo que se usa en lugar de otra cosa que no se puede medir directo (SHAP de LightGBM en lugar del de TabPFN). |
| **SHAP** | Método basado en los valores de Shapley (teoría de juegos) que reparte cada predicción entre las features según su aporte. El peso por bloque es la suma del aporte medio absoluto de sus features. |
| **Determinismo** | Misma entrada, misma salida. Necesario para reproducir resultados. |
| **Muestreo por *hash*** | Elegir filas con una función *hash* de su identificador: reproducible y sin cargar todo en memoria. |

### 14.4 Nombres de columnas y features que aparecen en el código y el anexo

| Nombre | Qué es |
|---|---|
| `Cancelled` | 1 si el vuelo se canceló. |
| `DepDelay` / `ArrDelay` | Demora de salida / de llegada, en minutos. |
| `DepDel15` | 1 si la demora de salida es ≥ 15 min (vacía en casi todos los cancelados). |
| `LateAircraftDelay`, `CarrierDelay`, `NASDelay`, `WeatherDelay`, `SecurityDelay` | Minutos de demora por causa. Solo EDA. |
| `Tail_Number` | Matrícula. |
| `Reporting_Airline`, `Origin`, `Dest` | Aerolínea, origen y destino (códigos IATA). |
| `previo_estado` | Estado del avión que llega en el corte (5 valores, ver §7). |
| `previo_atraso_conocido` | Atraso del avión que llega conocido en el corte (cota inferior si no salió). |
| `previo_margen_programado` | Minutos programados entre la llegada del tramo previo y nuestra salida. |
| `previo_holgura_restante` | Margen programado − atraso conocido. |
| `tramo_del_dia` | Número de tramo del avión en el día (1, 2, 3…). |
| `cadena_inconsistente` | El tramo previo no conecta con nuestro origen o llega después de nuestra salida. Se excluye. |
| `salidas_2h`, `demora_media_2h`, `pct_demora15_2h` | Salidas reales en las 2 h previas al corte, su demora media y el % demorado. |
| `programadas_2h`, `pendientes_2h` | Salidas programadas en esa ventana, y programadas − salidas. |
| `aerolinea_*_3h` | Lo mismo para la red de la aerolínea, en las 3 h previas. |
| `tmpf`, `sknt`, `rafaga`, `vsby`, `p01i`, `techo_pies` | Temperatura (°F), viento (nudos), ráfagas, visibilidad (millas), precipitación de la última hora (pulgadas), techo de nubes (pies). |
| `tormenta`, `nieve`, `congelante`, `lluvia`, `niebla` | Fenómenos del METAR. |
| `avisos_ground_stop_6h`, `avisos_gdp_6h` | Avisos de GS y de GDP enviados en las 6 h previas al corte. |
| `avisos_cancelacion_6h` | Avisos que **cancelan un GS o un GDP** (fin de la restricción), no cancelaciones de vuelos. |
| `avion_edad`, `asientos`, `avion_modelo` | Datos del registro de la FAA. |
| `tasa_aerolinea_origen_hora_mes`, `tasa_ruta`, `tasa_aerolinea_origen` | Tasas históricas suavizadas (la primera es también el baseline). |

### 14.5 Herramientas

| Herramienta | Para qué se usó |
|---|---|
| **polars** | Procesar ≈ 20 M filas rápido. Su `join_asof` pega a cada vuelo el último dato anterior al corte. |
| **parquet** | Formato de archivo por columnas, comprimido y rápido de leer. |
| **LightGBM**, **CatBoost**, **scikit-learn** | Modelos y métricas. |
| **tabpfn-client** | Cliente de la API de TabPFN. |
| **shap** | Explicación del modelo. |
| **pytest** | Los 27 tests anti-leakage. |
| **Gemini** (`agy`) | Auditoría independiente de *leakage* con otro laboratorio de IA. |

### 14.6 Aerolíneas y aeropuertos que aparecen en la presentación

- **Aerolíneas:** UA = United Airlines · DL = Delta Air Lines · F9 = Frontier Airlines.
- **Aeropuertos del protagonista:** DEN = Denver · SFO = San Francisco.
- **Los 30 aeropuertos:** ATL Atlanta · DFW Dallas/Fort Worth · DEN Denver · ORD Chicago O'Hare · CLT Charlotte · LAX Los Ángeles · LAS Las Vegas · PHX Phoenix · SEA Seattle · LGA Nueva York LaGuardia · MCO Orlando · DCA Washington Reagan · BOS Boston · SFO San Francisco · EWR Newark · JFK Nueva York JFK · DTW Detroit · MSP Minneapolis · IAH Houston Intercontinental · SLC Salt Lake City · MIA Miami · BNA Nashville · BWI Baltimore · PHL Filadelfia · SAN San Diego · AUS Austin · FLL Fort Lauderdale · MDW Chicago Midway · TPA Tampa · DAL Dallas Love Field.

---

## 15. Checklist antes de exponer

- [ ] Puedo contar el proyecto en un minuto sin mirar (§1).
- [ ] Sé de memoria los números de §2.
- [ ] Puedo explicar por qué 2 horas y por qué dos modelos.
- [ ] Puedo dibujar la línea de tiempo del corte y explicar qué es el *leakage*.
- [ ] Puedo explicar la trampa de las cadenas inconsistentes y por qué limita el resultado de C.
- [ ] Puedo explicar los cinco estados del avión que llega.
- [ ] Puedo explicar la log-loss con el ejemplo de 0,22 contra 1,61.
- [ ] Puedo explicar por qué accuracy engaña (99,2% sin predecir nada).
- [ ] Puedo explicar el criterio GO/NO-GO y por qué el registro FAA quedó afuera en C.
- [ ] Puedo explicar qué es TabPFN y por qué hay un LightGBM de respaldo.
- [ ] Puedo leer la tabla de la prueba, el IC95 y la calibración.
- [ ] Puedo contar el vuelo protagonista y cómo se eligió.
- [ ] Respondí en voz alta las 22 preguntas de §11.
