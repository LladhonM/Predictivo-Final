# Final Análisis Predictivo (vuelos) — Estado del proyecto

Documento para retomar el trabajo en otra sesión. **Leer esto primero.** Se actualiza al cerrar cada etapa y cada experimento.

**Última actualización:** 2026-12-14 (**presentación de 42 diapositivas en Canva**, tras fusionar 13–15 y 21–22; guion oral y guía de estudio escritos; **final el 2026-12-14**)

## 0. Dónde está cada cosa (entrega)

| Entregable | Dónde |
|---|---|
| Presentación en Canva (**42 diapositivas** desde el 2026-12-14: 35 + 7 de anexo; notas del orador en cada una) | **https://www.canva.com/d/VnXlspS7DdxgvB-** (edición) · https://www.canva.com/d/X8KTYtZF8OKwyYO (vista) · design id `DAHdprVZip0` |
| PDF de respaldo de la presentación | `presentacion/sale_a_horario_final.pdf` (42 páginas, exportado de Canva el 2026-12-14, después de las fusiones) |
| Guion oral con tiempos (13:10 + 1:50 de margen) | `presentacion/guion_oral.md` |
| Guía de estudio para la defensa | `docs/guia_de_estudio.md` |
| Borrador con las 6 plantillas originales (se puede borrar) | Canva `DAHdpq_2bUM` («¿Sale a horario?», tiene además 3 páginas generadas por la IA de Canva) |
| Piezas de tablero (PNG 4K) y su código | `presentacion/tablero/`, `presentacion/tablero.py` (paletas split-flap), `presentacion/piezas.py` (tiras, tablas, diagramas) |
| Media ids de Canva de cada pieza | `presentacion/ids_canva.txt` |
| Notebooks (ejecutadas, con conclusiones) | `notebooks/01_datos_y_features.ipynb`, `02_eda.ipynb`, `03_modelado.ipynb`, `04_evaluacion_final.ipynb` (generadas por `notebooks/generar_notebooks.py`, kernel `final-vuelos`) |
| Scripts de la consigna | `src/entrenar_modelo_final.py` (entrena y guarda) · `src/aplicar_modelo.py` (aplica a la prueba; **no volver a correr**: ~17 M créditos de TabPFN) |

## 1. Qué es el proyecto

- **Consigna:** examen final individual de Análisis Predictivo (ITBA 82.05). Dataset propio, caso de negocio, EDA, evaluación, baseline, selección de modelos, modelo final, limitaciones y conclusiones. Presentación de 15 minutos en formato ITBA (en **Canva**), más dos scripts: uno que entrena y guarda el modelo final y otro que lo aplica a la prueba.
- **Caso:** dos horas antes de cada salida, predecir para vuelos de EE.UU. (30 aeropuertos de origen principales, 2022–2026) la probabilidad de **cancelación** (modelo C) y de **demora de 15 minutos o más dado que sale** (modelo D).
- **Antecedente:** el 2026-12-13 se descartó el enfoque de tenis ATP (`../Final Predictivo/`, intacto). El usuario lo dejó porque "no me convenció del todo".

## 2. Estado actual

| Etapa | Estado | Dónde |
|---|---|---|
| Diseño | ✅ aprobado por el usuario | `docs/spec_diseno.md` |
| Plan fase 1 (adquisición de datos) | ✅ escrito; ⏳ falta ejecutarlo | `docs/plan_fase1_adquisicion.md` |
| Vuelos BTS (espejo HF) 2022-01 a 2026-05 | ✅ 53 meses, 30.538.500 vuelos (19.812.639 desde los 30 principales) | `data/processed/bts/bts_AAAA_MM.parquet` (`src/descargar_bts_espejo.py`) |
| Registro de aviones FAA | ✅ 319.962 vigentes + 217.006 dados de baja | `data/processed/aviones_faa.parquet` (`src/procesar_registro_faa.py`) |
| 30 aeropuertos principales (2022–2024) | ✅ ATL, DFW, DEN, ORD, CLT, LAX, LAS, PHX, SEA, LGA, MCO, DCA, BOS, SFO, EWR, JFK, DTW, MSP, IAH, SLC, MIA, BNA, BWI, PHL, SAN, AUS, FLL, MDW, TPA, DAL | `data/processed/aeropuertos_principales.csv` |
| Aeropuertos (zona horaria y estación IEM) | ✅ 380; los 30 principales con estación; 31 destinos sin estación (Alaska, Hawái y otros) con zona horaria cargada a mano | `data/processed/aeropuertos.parquet` |
| Clima IEM | ✅ 139 estaciones necesarias (161 con extras), 7.555.804 reportes, sin fallas | `data/raw/clima/`, `data/processed/clima_metar.parquet` |
| Avisos FAA (GDP / Ground Stop) | ❌ fuera de alcance por el plazo | — |
| Features con corte a 2 h | ✅ 19,75 M vuelos, 74 columnas; se reconstruyen cuando terminen clima y avisos | `src/features.py`, `src/construir_features.py` → `data/processed/features/features_AAAA.parquet` |
| Avisos FAA (GS/GDP) | ✅ 43.065 avisos en 1.613 días (2021-12-31 a 2026-05-31), sin fallas | `src/descargar_avisos_faa.py`, `reports/fuente_avisos_faa.md` (investigación de Gemini, verificada) |
| Auditoría de leakage (Gemini) | ✅ 5 hallazgos, todos atendidos (ver §3, decisiones 11–15) | `reports/auditoria_leakage_gemini.md` |
| EDA | ✅ preliminar (10 figuras) | `src/eda.py` → `reports/figuras/`, `reports/eda_numeros.md` |
| Modelado | ⏳ ablación preliminar corriendo; scripts de la consigna y evaluación escritos | `src/modelado.py`, `src/experimentos.py`, `src/experimento_tabpfn.py`, `src/entrenar_modelo_final.py`, `src/aplicar_modelo.py`, `src/evaluar_prueba.py` |
| Tests | ✅ 27 pasan (`.venv/bin/python -m pytest`) | `tests/` |

## 3. Decisiones (con su porqué)

1. **Horizonte de 2 horas** antes de la salida: permite usar el avión que llega. En el 50% de los vuelos demorados hay `LateAircraftDelay > 0` (septiembre de 2026).
2. **Recorte:** 30 aeropuertos de origen principales por volumen en 2022–2024, período 2022-01 a 2026-09. La cadena del avión usa todos los vuelos del país.
3. **Dos modelos encadenados** (pedido del usuario: cancelación y demora deben ser distinguibles). P(demorado) = (1 − P_C) · P_D.
4. **Partición:** walk-forward con validación en 2024 y en 2025; el modelo final se entrena con 2022–2025; la prueba (2026-01 a 2026-09) se mira **una sola vez**.
5. **Métrica principal:** log-loss. Secundarias: PR-AUC, ROC-AUC y calibración. Métrica de negocio: precisión y cobertura de las alertas.
6. **GO/NO-GO:** mejora la log-loss en los dos pliegues con una mejora relativa media ≥ 0,1%; entre candidatos a menos de 0,1%, gana el más simple.
7. **TabPFN-4 por API** como candidato (pedido del usuario). El usuario tiene **40 millones de *tokens* utilizables en un mismo día**. Se estima el costo con `estimate_cost()` antes de correr, y el token va en la variable de entorno `TABPFN_TOKEN`.
8. **Gemini (`agy`)** hace una auditoría independiente de *leakage* cuando estén las features.
9. **Descarga del BTS:** el 2026-12-13, cerca de las 17:40, el sitio cortaba todas las conexiones (ECONNRESET), tanto desde esta Mac como desde otra IP. Era una caída del sitio, no un bloqueo nuestro. Antes de eso, la velocidad medida fue de unos 150 KB/s por conexión. No se llegó a medir si las conexiones en paralelo aceleran la descarga.
10. **Fuente de los vuelos: espejo de Hugging Face `rwcitek/bts`** (decisión del 2026-12-13; el final es el 2026-12-14). Son los mismos archivos mensuales del BTS en parquet, con las 108 columnas originales, de 2021-03 a 2026-05. Baja a ~3,9 MB/s, contra ~150 KB/s del BTS. **Por eso el período pasa a 2022-01–2026-05 y la prueba, a enero–mayo de 2026.** Hay que citarlo como copia de terceros del BTS en la presentación.
11. **Cancelado de otros vuelos: nunca se usa** (ni del avión que llega ni en congestión). El BTS no dice cuándo se decidió la cancelación. En su lugar: "debía salir hace X min y no salió" (cota inferior conocida en el corte).
12. **Vuelos sin matrícula: excluidos** (el BTS solo la deja vacía en cancelados → 100% de cancelación).
13. **Cadena del avión inconsistente: excluida del modelado** (`cadena_inconsistente`: el tramo previo no termina en nuestro origen o llega después de nuestra salida). Es el 3–4% de los vuelos pero el **31–40% de las cancelaciones**: el BTS registra el avión que terminó volando (cambios de avión), no el planificado en el corte. Limitación para la presentación.
14. **Features sacadas del modelo:** `tramos_del_dia` (cuenta tramos posteriores; lo marcaron Gemini y la revisión propia) y `previo_conecta` (artefacto de cambios de avión). Tampoco la marca de baja del registro FAA.
15. **Auditoría Gemini atendida:** tasas históricas fuera del año (cada año de entrenamiento usa las tasas de los otros); `salida_real` sin mirar `Cancelled`; comparación estricta en el corte (−1 µs); METAR exigido 5 min antes del corte; salidas con más de 1 h de adelanto descartadas (errores de datos).
16. **Clima:** IEM responde 429 con pedidos en paralelo → uno por vez. Se bajan las estaciones de los 30 orígenes y los destinos hasta cubrir el 95% de los vuelos (150 destinos); el 5% restante queda sin clima de destino.
17. **Avisos FAA:** la lista diaria `adv_list` trae aeropuerto, tipo y hora de envío (UTC); feature = avisos GS / GDP / cancelación enviados en las 6 h previas al corte, en origen y destino.
18. **Canva:** la subida de imágenes funciona (create-upload-url + POST); logo ITBA = asset `MAHdpfhrJ2Q`. No hay plantillas de marca.
19. **TabPFN-4 por API:** costo verificado con `estimate_cost`: 500k contexto + 500k validación ≈ 2 M tokens por pliegue (se usa esto); 1,5 M + 2 M ≈ 17,8 M. Token en `~/.tabpfn_token` (lo guardó el usuario; el código no lo imprime).
20. **Tasas históricas → target encoding fuera de pliegue** (5 pliegues por hash): excluir el año entero mezclaba niveles (2022 tuvo el doble de cancelaciones que 2023) y dejaba al modelo C peor que el baseline.
21. **TabPFN-4 por API — uso y reproducibilidad:** el límite es de **40 M créditos que se renuevan el 2027-01-01** (no diario); a las ~19:00 del 2026-12-13 iban 6,08 M usados. Aplicar TabPFN a la prueba cuesta ~11 M por modelo (500k contexto + 1,86 M vuelos). Las predicciones son **deterministas** (dos corridas idénticas, diferencia 0, `random_state=0`). El servidor resuelve `model_version = v4`, `n_estimators = 4`, `pricing_version = tabpfn_v4_2026_11`: se fija `n_estimators=4` y se documenta la versión.

### Presentación: referencias de estilo del usuario (2026-12-13)

El usuario pasó dos presentaciones de Canva "con muy buen estilo y originales" para inspirarse y **no hacer una presentación genérica**:
- https://canva.link/uxm0d1v6drwvenc
- https://canva.link/bjbwm7wc8oyafgr

Al llegar a la presentación: revisarlas (resolve-shortlink / read-design) y **preguntarle todo al usuario** antes de diseñar (pidió que se le pregunte).

**Lo que las hace no genéricas (análisis, 2026-12-13):** una metáfora visual del tema que recorre todo el deck (NEXO: tazas como columnas, pizarra de bar, cinta y manchas de café; Mujer Vital: mascota estrella y motivo de diagrama), etiqueta de sección arriba a la izquierda, paleta corta de 2–3 colores más neutro, ilustración/textura en vez de fotos, una idea por diapositiva con los datos dentro de objetos del tema.

**Decisiones de diseño del usuario:**
1. Metáfora: **tablero de partidas del aeropuerto** (fondo oscuro, letras ámbar monoespaciadas tipo split-flap; cada sección es un "vuelo"; estados A TIEMPO / DEMORADO / CANCELADO = nuestras tres clases).
2. **"Formato ITBA" no impone nada** (aclaración del usuario): solo significa una presentación bien hecha. Sin restricciones de marca.
3. **Luz mixta:** portada, separadores de sección y resultados clave en el tablero oscuro con ámbar; diapositivas de contenido (EDA, gráficos, tablas) en tarjetas crema claras con una tira de tablero arriba como etiqueta de sección.
4. **Vuelo protagonista real** que recorre la presentación (portada → dónde estaba su avión a T−2h → qué predijo el modelo → qué pasó). Se elige de la prueba después de la evaluación, y se muestra aunque el modelo haya fallado (nada de elegir el caso lindo).
5. **Estructura:** sin número fijo de diapositivas; el usuario prefiere **muchas diapositivas cortas, cada una con un solo golpe de impacto**. Hilo: Problema → Datos → EDA → **Modelo (lo más importante, el bloque más largo)**, y anexo aparte para preguntas.
6. **Sin "detalles chicos"** debajo de los golpes (por ejemplo, "19 millones de vuelos, 30 aeropuertos…" bajo "1 de cada 5"): el golpe va solo. **Sin la diapositiva del espejo HF** (son los mismos datos del BTS, no hace falta aclararlo); las limitaciones de la información van en la diapositiva de límites. Guion: `presentacion/guion.md`.
7. **Paleta: grafito + ámbar.** Tablero `#1B1D21` con letras `#FFB000`; tarjetas crema `#F4EEE1`; datos azul `#257DE0` (demora) y naranja `#F47230` (cancelación), validados con la skill dataviz sobre crema (el naranja da 2,5:1 de contraste → siempre con etiquetas visibles); estados A TIEMPO `#2FB872`, DEMORADO ámbar, CANCELADO `#E5484D`. Los gráficos se renderizan con fondo crema.
8. **Assets ya subidos a Canva** (media ids): logo ITBA `MAHdpfhrJ2Q`; 01 `MAHdpliV8CM`, 02 `MAHdpucZir0`, 03 `MAHdppj1kYY`, 04 `MAHdpuRN6ic`, 05 `MAHdpsNTfaQ`, 06 `MAHdpgFLUnU`, 07 `MAHdpk_CWA4`, 08 `MAHdpkY0ITk`, 09 `MAHdpjOt6hk`, 10 `MAHdpsWnqPs`, 13 ablación `MAHdptdhUl0`; 11 `MAHdpqhlNyU`, 12 `MAHdpg2dy8M`, 14 `MAHdpkqUV00`. Las 60 piezas de tablero, en `presentacion/ids_canva.txt`.
9. **Tablero como imagen, textos editables** (2026-12-13 ~19:45): el conector de Canva no deja elegir tipografía para texto nuevo (sale en Arial). El usuario eligió: las piezas de tablero (portada, tiras `AP1xx · SECCIÓN · ESTADO`, golpes en paletas, separadores, tablas de resultados) se dibujan en Python como PNG 4K (`presentacion/tablero.py`, `presentacion/piezas.py`; paletas split-flap en DIN Condensed, rótulos en SF Mono) y **títulos, textos y notas quedan editables en Canva**. Pidió "más contraste y mejor diseño" que el primer borrador de tablero: paletas casi negras con ranura, muescas y la mitad inferior en sombra.
10. **Portada con vuelos reales:** el tablero de la portada muestra salidas reales de DEN del 25/01/2026 alrededor del protagonista con su estado real (DL2235 cancelado, UA732 a tiempo, F93930 demorado, UA578 demorado, UA482 a tiempo) y el UA1812 en "?"; el reloj marca 11:35 (= corte de 2 h).
11. **Cambio respecto del guion:** "1 de cada 100 se cancela" pasó a **"1 de cada 70"**: en todos los vuelos de los 30 aeropuertos la tasa es 1,46% (0,94% recién después de excluir las cadenas inconsistentes, que no corresponde al planteo del problema). La diapositiva de algoritmos (AP127) usa la comparación completa D y C. Se agregó un separador ANEXO: 38 diapositivas + 7 de anexo = 45.
12. **Armado en Canva:** 6 diapositivas de muestra aprobadas por el usuario → `merge-designs` (una sola operación con las páginas repetidas) crea el diseño final de 45 páginas a partir de ellas → cada página se rellena con `replace_text` (conserva el formato) y `insert_fill`. El usuario dio permiso total sobre Canva ("Tenés todos los permisos de canvas que necesites").
13. **Fusiones para llegar con el tiempo (2026-12-14, pedido del usuario):** la hora del día, la congestión y el clima (antes 13, 14 y 15) quedaron en la diapositiva 13, con sus tres gráficos; la partición y el baseline (antes 21 y 22) quedaron en la 19. Notas del orador combinadas. El deck pasó de 45 a 42 páginas. Las tiras `AP1xx` quedaron con saltos (AP112 → AP115, AP120 → AP122): solo estético; renumerarlas exige regenerar y subir las tiras.

## 4. Hechos verificados de las fuentes (2026-12-13)

- **Espejo HF, por año:** cancelados 2,7% (2022), 1,3% (2023), 1,4% (2024), 1,5% (2025), 2,3% (2026 ene–may); demora ≥ 15 entre los que salen 20,5–21,7%; sin matrícula 0,2–0,5%.

- **BTS PREZIP:** hay datos hasta 2026-09. Cada mes es un zip de ~28 MB y un CSV de 258 MB, y se baja a unos 150 KB/s.
- **Septiembre de 2026:** 570.266 vuelos en 353 aeropuertos de origen y 12 aerolíneas.
  - `DepDel15` del 22,9%; 0,85% cancelados.
  - Causas de cancelación: 40% NAS, 34% clima, 26% aerolínea.
  - Matrícula presente en el 99,9% de los vuelos y en el 87,5% de los cancelados.
  - `DepDel15` viene vacío en el 96% de los cancelados.
  - Los 30 aeropuertos principales concentran el 65% de las salidas.
- **IEM:** el METAR horario responde por CSV, y el geojson de cada red trae `tzname`.
- **Registro de la FAA:** devuelve 403 a `curl` (Akamai), por eso se bajó a mano. El zip trae `MASTER`, `DEREG`, `ACFTREF`, `ENGINE`, `DEALER`, `RESERVED` y `DOCINDEX`.
- **API de TabPFN-4:** hasta 10 millones de filas de entrenamiento y 1 millón de predicción por pedido; 5 millones de *tokens* por día en el plan gratuito.

## 5. Registro de experimentos

| # | Modelo | Experimento | Log-loss 2024 | Log-loss 2025 | Mejora relativa media | Veredicto |
|---|---|---|---|---|---|---|
| P1 | D | Ablación preliminar (LightGBM, 1,5 M): baseline 0,4869 → +avión que llega 0,3786 → +congestión 0,3636 → +clima 0,3607 (media 2024–2025) | — | — | −26% | Preliminar (clima de destino incompleto, tasas fuera del año) |
| P2 | C | Ablación preliminar, solo 2024: baseline 0,0402 → +congestión 0,0254 → +clima 0,0247 | 0,0247 | — | −38% | Preliminar |
| A1 | D | Ajuste (pliegue 2025, 1,5 M): base 0,36101; hojas 63/255 ≈ igual; **lr 0,02 + 255 hojas 0,36041**; curva 0,5 M 0,36374 / 4 M **0,35900** | — | 0,359–0,364 | — | Más datos ayudan; hiperparámetros casi no |
| 01 | D | **Ablación definitiva** (LightGBM, 1,5 M; log-loss 2024 / 2025): baseline 0,4806 / 0,4931 → +programación 0,4778 / 0,4899 → +avión que llega 0,3747 / 0,3835 → +congestión 0,3592 / 0,3689 → +clima 0,3565 / 0,3661 → +registro FAA 0,3558 / 0,3660 → +avisos FAA **0,3524 / 0,3607** | 0,3524 | 0,3607 | −26,7% vs baseline | Todos los bloques GO (registro FAA justo: 0,105%) |
| 02 | C | **Ablación definitiva**: baseline 0,0404 / 0,0457 → LGBM históricas 0,0404 / 0,0450 → +programación 0,0421 / 0,0455 (**NO-GO**) → +avión que llega 0,0317 / 0,0375 → +congestión 0,0260 / 0,0324 → +clima 0,0252 / 0,0319 → +registro FAA 0,0254 / 0,0322 (**NO-GO**) → +avisos FAA 0,0250 / 0,0316 | 0,0250 | 0,0316 | −33% vs baseline | Registro FAA NO-GO; programación en revisión (selección hacia atrás) |
| T1 | D | **TabPFN-4 API (500k contexto) vs LightGBM**, mismos 500k de validación: 2024 TabPFN **0,35077** / LGBM mismo contexto 0,35625 / LGBM 1,5 M 0,35318; 2025 TabPFN **0,35724** / 0,36291 / 0,36004 | 0,3508 | 0,3572 | −0,7% vs LGBM 1,5 M | **GO** (mejora en los dos pliegues) |
| T2 | C | **TabPFN-4 API (500k) vs LightGBM**, mismos 500k: 2024 TabPFN **0,02312** (PR-AUC 0,388) / LGBM mismo contexto 0,02551 / LGBM 1,5 M 0,02450 (0,335); 2025 TabPFN **0,03062** (0,305) / 0,03270 / 0,03201 (0,272) | 0,0231 | 0,0306 | −5% vs LGBM 1,5 M | **GO** claro |
| S1 | C | Selección hacia atrás (LGBM): 7 bloques 0,02504 / 0,03162; **sin registro FAA 0,02514 / 0,03149**; sin registro FAA ni programación 0,02562 / 0,03156 | — | — | — | Registro FAA fuera (NO-GO hacia adelante); programación adentro |
| T3 | D | Promedio TabPFN + LGBM (validación 200k): 2024 0,34973 → 0,34945 (+0,08%); 2025 0,35737 → 0,35705 (+0,09%) | — | — | < 0,1% | **NO-GO** → D = TabPFN solo |
| T4 | C | TabPFN con 6 bloques (validación 200k): vs LGBM 1,5 M −5,4% / −4,1%; promedio vs TabPFN +0,827% / +0,013% | 0,02240 | 0,03020 | +0,42% | **GO** (en 2025 por muy poco) → C = promedio TabPFN + LGBM |
| A2 | C | Ajuste (pliegue 2025): base 0,03142; **lr 0,02 + 255 hojas 0,03124**; hojas 63 0,03125; curva 0,5 M 0,03221 | — | 0,031–0,032 | — | Idem |

## 6. Próximos pasos

**Estado (2026-12-13 ~20:30):** notebooks 01–04 y presentación hechas (ver §0).
- Notebooks: `notebooks/generar_notebooks.py` genera las cuatro; se ejecutan con `.venv/bin/jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=final-vuelos notebooks/0*.ipynb`. **Ojo:** el generador reescribe las cuatro sin salidas; siempre re-ejecutar las cuatro después de correrlo. La 04 no llama a TabPFN (lee `data/processed/predicciones_prueba.parquet`).
- Presentación: revisión final del usuario pendiente. Para cambiar un texto: editar en Canva directamente. Para cambiar una pieza de tablero: editar `presentacion/piezas.py`, correr `.venv/bin/python presentacion/piezas.py`, subir el PNG (create-upload-url + POST) y reemplazar la imagen de la página.
- Opcional: borrar el borrador de Canva `DAHdpq_2bUM`.

## 5b. Resultado en la prueba (2026-01..05, única mirada — `reports/evaluacion_prueba.md`)

| | Baseline | Modelo final | Mejora |
|---|---|---|---|
| **D** log-loss | 0,4921 | **0,3617** | −26,5% (IC95 por días de la diferencia: [−0,1369; −0,1237]) |
| D PR-AUC / ROC-AUC | 0,342 / 0,661 | **0,694 / 0,835** | pseudo-R² ≈ 0,30 |
| **C** log-loss | 0,0664 | **0,0361** | −45,6% (IC95: [−0,0452; −0,0185]) |
| C PR-AUC / ROC-AUC | 0,024 / 0,687 | **0,528 / 0,939** | pseudo-R² ≈ 0,47 |

- 1.780.533 vuelos de prueba (C); 1.758.008 que salieron (D).
- **Negocio:** D alerta (P ≥ 0,5) el 13,0% de los vuelos, precisión 77,2%, cobertura 46,9%; el 10% más riesgoso concentra el 39,3% de las demoras (tasa 84,4%). C alerta el 0,5%, precisión 81,1%, cobertura 30,3%; el 10% más riesgoso concentra el **82,6%** de las cancelaciones.
- **Accuracy (umbral 0,5):** D 85,6% (piso trivial 78,5%); C 99,0% (piso 98,7%).
- **Por mes:** D mejora 25–28% todos los meses; C 58% en enero (tormenta), 54% feb, 40% mar, 27% abr–may.
- **Calibración:** D muy buena (predicha media 21,9% vs observada 21,5%). **C subestima** (1,05% vs 1,27%; decil superior 8,6% vs 10,4%): 2026 tuvo más cancelaciones que 2025. No se recalibra con la prueba (sería leakage): limitación.
- **Referencia (no usada para elegir):** C TabPFN solo 0,0359 / LightGBM solo 0,0377; D LightGBM solo 0,3628.
- **SHAP (LightGBM de respaldo, proxy):** D: avión que llega 37%, congestión 18%, programación 17%, históricas 11%, clima 8%, registro FAA 4%, avisos 4%. C: congestión 31%, programación 20%, históricas 18%, avión que llega 15%, clima 14%, avisos 2%.
- **Vuelo protagonista** (regla fija a ciegas, `reports/vuelo_protagonista.md`): **UA1812 DEN → SFO, 25/01/2026 13:35**; en el corte su avión ya había aterrizado (la noche anterior), DEN con 59 vuelos pendientes, sin nieve; modelo: P(cancela) 0,1%, P(demora | sale) 51,8%; **pasó: salió 19 min tarde (demorado)**.
- Créditos TabPFN: 28,8 M usados de 40 M (la aplicación gastó ~16,6 M). **No volver a correr `aplicar_modelo.py`** salvo necesidad (cuesta ~17 M).
- **Algoritmos D** (validación 2M, mismos 7 bloques; 2024 / 2025): logística 0,4140 / 0,4220 · LightGBM 0,3524 / 0,3607 · CatBoost 0,3514 / 0,3590 (−0,3% / −0,5% vs LGBM; ~10 min por ajuste) · promedio LGBM+CatBoost 0,3506 / 0,3586. Relativo a LightGBM: TabPFN −0,7% (en su propio subconjunto de validación) > promedio LGBM+CatBoost −0,5% > CatBoost −0,4% > logística +18%. Las comparaciones contra TabPFN se hicieron sobre subconjuntos distintos (500k / 2M): se comparan en términos relativos a LightGBM. **Algoritmos C** (validación 2M, 6 bloques; 2024 / 2025): logística 0,02739 / 0,03294 · LightGBM 0,02514 / 0,03149 · CatBoost 0,02477 / 0,03072 (−2,0% vs LGBM) · promedio LGBM+CatBoost 0,02423 / 0,03052 (−3,4%). Relativo a LightGBM: TabPFN −4,8% (en su subconjunto de validación) > promedio LGBM+CatBoost −3,4% > CatBoost −2,0% > logística +7%. Mejora posible no probada (créditos y tiempo): promedio TabPFN + CatBoost.

**Modelo final (models/config_final.json):** C = promedio de TabPFN-4 (contexto 500k, 6 bloques sin registro FAA) y LightGBM (4 M, mismos bloques); D = TabPFN-4 (contexto 500k, 7 bloques). Entrenado con 2022–2025. **Prueba 2026-01..05: aplicada una sola vez** (`src/aplicar_modelo.py`, ~22 M créditos de TabPFN; prueba de humo previa con 1.000 vuelos sin métricas).

### Pasos previos (esta sesión)

1. Ejecutar `docs/plan_fase1_adquisicion.md`. La descarga del BTS reintenta sola mientras el sitio esté caído.
2. Investigar el archivo histórico de avisos de la FAA con Gemini (tarea 9 del plan).
3. Con los datos completos: plan de la fase 2 (features con corte a 2 horas y tests anti-*leakage*).
