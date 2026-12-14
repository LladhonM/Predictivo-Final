# Guion — "¿Sale a horario?" (final Análisis Predictivo)

**Concepto:** tablero de partidas del aeropuerto. Cada diapositiva es un "vuelo" del tablero: la etiqueta de arriba dice `AP1xx · SECCIÓN · ESTADO`.
**Luz mixta:** portada, separadores y resultados clave en el tablero oscuro (grafito + letras ámbar, monoespaciada); contenido en tarjetas crema.
**Ritmo:** muchas diapositivas cortas, una idea y un golpe cada una, **sin "detalles chicos" debajo de los golpes**. Hilo: Problema → Datos → EDA → **Modelo** (el bloque más largo) → cierre. Anexo aparte.
**Vuelo protagonista:** un vuelo real de la prueba 2026, que se elige después de la evaluación y se muestra tal como salió.
**Marcas `{{…}}`:** números que se completan con la evaluación final.

---

## PROBLEMA

**00 · Portada (oscura)**
Tablero SALIDAS con el vuelo protagonista: `{{VUELO}}  {{ORIGEN}} → {{DESTINO}}  {{HORA}}  ?`
Título: **¿Sale a horario?** — Predecir cancelaciones y demoras 2 horas antes de cada vuelo.
Máximo Lladhon · Análisis Predictivo (82.05) · ITBA · diciembre de 2026.
> Notas: "Este vuelo sale en dos horas. ¿Sale a horario? Al final de la presentación les cuento qué pasó."

**01 · AP101 · PROBLEMA** — Número gigante: **1 de cada 5** vuelos sale con 15 minutos o más de demora.

**02 · AP102 · PROBLEMA** — Número gigante: **1 de cada 100** se cancela.

**03 · AP103 · PROBLEMA** — "Cuando el avión no llega, ya es tarde."
Dos horas antes todavía se puede actuar: cambiar el gate, la tripulación o el avión, o avisar al pasajero antes de que salga de casa.

**04 · AP104 · CASO DE NEGOCIO** — El centro de operaciones recibe, para cada vuelo y 2 horas antes, dos probabilidades:
- **C:** ¿se cancela?
- **D:** si sale, ¿sale demorado?
En el tablero: `A TIEMPO · DEMORADO · CANCELADO`.

**05 · AP105 · EN PRODUCCIÓN** — Cada 15 minutos, para los vuelos que salen en 2 horas: estado de la red (vuelos, METAR, avisos de la FAA) → features → modelos C y D → alertas ordenadas por riesgo.

## DATOS

**06 · AP106 · DATOS** — Cuatro fuentes cruzadas (tarjetas):
| Fuente | Qué aporta | Volumen |
|---|---|---|
| BTS On-Time Performance | vuelos, demoras, cancelaciones, matrícula | 30,5 M vuelos |
| METAR (IEM) | clima horario por aeropuerto | 7,6 M reportes, 161 estaciones |
| Registro FAA | edad y modelo de cada avión | 537 mil aviones |
| Avisos FAA (ATCSCC), scrapeados | Ground Stop y Ground Delay Program | 43 mil avisos |

**07 · AP107 · RECORTE** — Los 30 aeropuertos con más salidas (65% del tráfico) · ene 2022 → may 2026 · **19 M vuelos** a predecir. La cadena de cada avión usa los vuelos de todo el país.

**08 · AP108 · LA REGLA (oscura)** — Línea de tiempo: `── 12:00 CORTE ──── 14:00 SALIDA ──`.
Todo lo que usa el modelo ocurrió **antes del corte**. Lo verifican 27 tests automáticos. Un evento posterior al corte no puede cambiar ninguna feature.

## EDA

**09 · AP109 · EDA** — Golpe: **39% de los minutos de demora se heredan del vuelo anterior** (figura 05).

**10 · AP110 · EDA** — ¿Dónde está el avión que va a hacer tu vuelo, 2 horas antes? (figura 03).
Si "debía salir y no salió": **81% demorados**. Si ya aterrizó: 13%.

**11 · AP111 · EDA** — Cuanto más atraso trae el avión, más probable la demora (figura 04).

**12 · AP112 · EDA** — La demora se contagia a lo largo del día: **8% a las 6 h, 31% a las 19 h** (figura 02).

**13 · AP113 · EDA** — Congestión: más de 20 vuelos pendientes en el origen → **64% demorados** (figura 09).

**14 · AP114 · EDA** — Clima: tormenta en el origen → **61% demorados, 6% cancelados** (figura 06).

**15 · AP115 · EDA** — Avisos de la FAA: con Ground Stop o GDP → **48% demorados** contra 19% (figura 10).

**16 · AP116 · EDA** — Las cancelaciones llegan en tormentas: el 5% de los días concentra el **33%** (figura 07). El peor día: 25 de enero de 2026, con **34%** cancelados.

## MODELO

**17 · Separador (oscura)** — Tablero: `AP117 · MODELO · EMBARCANDO`.

**18 · AP118 · DOS MODELOS** — C = P(cancela). D = P(demora | sale).
P(demorado) = (1 − C) · D · P(a tiempo) = (1 − C) · (1 − D).
Pedido: que cancelación y demora sean distinguibles.

**19 · AP119 · MÉTRICA** — **Log-loss**, porque las probabilidades se usan para decidir. Más PR-AUC y pseudo-R².
Golpe: en cancelación, "nunca se cancela nada" tiene **99,2% de accuracy**. Por eso no usamos accuracy.

**20 · AP120 · PARTICIÓN** — Walk-forward: entrena 2022–23 → valida 2024; entrena 2022–24 → valida 2025; modelo final 2022–25 → **prueba ene–may 2026, mirada una sola vez**.

**21 · AP121 · BASELINE** — Lo que dice el itinerario: tasa histórica por aerolínea × origen × hora × mes. Pseudo-R² **0,06** en D: el itinerario casi no sabe nada. **Lo que importa es lo que pasa ese día.**

**22 · AP122 · LEAKAGE (oscura)** — "Un modelo demasiado bueno es una alarma."

**23 · AP123 · LEAKAGE** — La trampa más grande: cadenas del avión inconsistentes. Son el **3% de los vuelos y el 40% de las cancelaciones**. El BTS registra el cambio de avión *después* de ocurrido → excluidas.

**24 · AP124 · LEAKAGE** — Otras cuatro trampas, corregidas:
- matrícula vacía solo en cancelados;
- la marca de cancelado de otros vuelos (no se sabe cuándo se decidió);
- tramos posteriores del avión;
- tasas históricas que veían su propio target.
Auditoría cruzada: yo y **Gemini** (otro laboratorio) por separado.

**25 · AP125 · ABLACIÓN** — Cuánto vale cada fuente (figura 13): **+ avión que llega** es el salto. El algoritmo no hace la diferencia: la información sí.

**26 · AP126 · GO / NO-GO** — Tabla con cada bloque y su veredicto (criterio fijado antes: mejora en los dos años y ≥ 0,1%). `{{TABLA_GO}}`

**27 · AP127 · ALGORITMOS** — Tablero de resultados: logística · LightGBM · CatBoost · promedio. `{{TABLA_ALGORITMOS}}`

**28 · AP128 · TABPFN** — Un modelo fundacional para tablas: con **un tercio de los datos** le gana a LightGBM en los dos años. `{{TABLA_TABPFN}}`

**29 · AP129 · MODELO FINAL (oscura)** — `{{CONFIG_FINAL}}`

**30 · AP130 · PRUEBA (oscura, tablero)** — D: log-loss `{{D}}` contra baseline `{{D_BASE}}` (−`{{D_MEJORA}}`%, IC95 `{{D_IC}}`). C: `{{C}}` contra `{{C_BASE}}`.

**31 · AP131 · CALIBRACIÓN** — Cuando dice 70%, pasa el 70% (figura 11).

**32 · AP132 · NEGOCIO** — De cada 10 alertas de demora, **`{{PRECISION}}`** son reales; anticipamos el **`{{COBERTURA}}`%** de las demoras. El 10% de vuelos más riesgoso concentra el `{{DECIL}}`%.

**33 · AP133 · ESTRÉS** — Enero de 2026, la tormenta: cómo rindió mes por mes. `{{POR_MES}}`

**34 · AP134 · QUÉ MIRA EL MODELO** — SHAP por bloque (figura 12).

**35 · AP135 · EL VUELO PROTAGONISTA** — A las `{{CORTE}}`: su avión `{{ESTADO_AVION}}`, `{{CLIMA}}`. El modelo dijo `{{P}}`. Pasó: `{{REAL}}`.

**36 · AP136 · LÍMITES Y MEJORAS** — Lo que el modelo no puede saber: lo que pasa en las 2 horas (fallas, esperas en pista). Lo que los datos no dicen: el avión planificado (el BTS registra el que voló), cuándo se decidió una cancelación, el pronóstico (usamos el clima observado). Mejoras: pronóstico TAF, datos de tripulación, horizonte variable, más años con TabPFN.

**37 · Cierre (oscura)** — Tablero: `AP137 · CONCLUSIONES · ATERRIZADO`. Tres frases.

## ANEXO
- A1 · Lista de features por bloque.
- A2 · Tabla completa de experimentos (ablación, ajuste, curva de aprendizaje).
- A3 · Pseudo-R² y accuracy con su piso trivial.
- A4 · Auditoría de leakage de Gemini: hallazgos y correcciones.
- A5 · Reproducibilidad: scripts, comandos, costo de TabPFN.
- A6 · Los 30 aeropuertos.
