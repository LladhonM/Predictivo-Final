# Spec de diseño — Final Análisis Predictivo: disrupciones de vuelos a 2 horas de la salida

**Fecha:** 2026-12-13 · **Estado:** aprobado por partes en la conversación; pendiente de revisión final del usuario.
**Reemplaza:** el enfoque de tenis ATP (`../Final Predictivo/`), que queda intacto como antecedente.

## 1. Caso de negocio

Dos horas antes de cada salida programada, el centro de operaciones de la aerolínea recibe, para cada vuelo, la probabilidad de que **se cancele** y la de que **salga demorado**. Con eso puede reasignar gates y tripulaciones, preparar aviones de reserva o avisar al pasajero antes de que salga hacia el aeropuerto.

El horizonte de 2 horas es la decisión central del diseño: alcanza para actuar y permite usar el estado del avión que va a hacer el vuelo.

## 2. Unidad de observación y targets

- **Unidad:** un vuelo programado de una aerolínea que reporta al BTS, con salida desde uno de los **30 aeropuertos de origen** del recorte.
- **Dos modelos encadenados** (el usuario pidió que cancelación y demora sean distinguibles):
  - **Modelo C — cancelación.** Target `Cancelled` (1 si se canceló). Corre sobre todos los vuelos programados. Tasa de alrededor del 0,85% (septiembre de 2026).
  - **Modelo D — demora dado que sale.** Target `DepDelay ≥ 15` minutos. Corre sobre los vuelos que no se cancelaron. Tasa de alrededor del 23%.
  - **Combinación:** P(cancelado) = P_C; P(demorado) = (1 − P_C) · P_D; P(a tiempo) = (1 − P_C) · (1 − P_D).
- **Desviados:** cuentan como vuelos que salieron, con su demora de salida.
- `DepDel15` viene vacío en el 96% de los cancelados, así que los targets se construyen explícitamente desde `Cancelled` y `DepDelay`.

## 3. Datos

> **Cambio del 2026-12-13:** el sitio del BTS estuvo caído y el final es el 2026-12-14. Los vuelos se bajan del espejo de Hugging Face `rwcitek/bts` (archivos mensuales del BTS en parquet, 2021-03 a 2026-05). El período pasa a **2022-01–2026-05** y la prueba, a **enero–mayo de 2026**. El clima se pide en un solo pedido por estación, empezando por los 30 aeropuertos de origen.

### 3.1 Fuentes (verificadas el 2026-12-13)

| Fuente | Uso | Acceso | Verificado |
|---|---|---|---|
| BTS *Reporting Carrier On-Time Performance* (PREZIP mensual) | Vuelos, targets y cadena de cada avión | Script | Disponible hasta 2026-09. ~28 MB zip / 258 MB CSV por mes. Unos 150 KB/s, es decir, ~3 min por mes |
| IEM ASOS (METAR horario) | Clima de origen y destino | Script (`asos.py`) | Responde en CSV: visibilidad, techo de nubes, viento, ráfagas, precipitación y fenómenos |
| IEM metadatos de red (`geojson/network/<ST>_ASOS.geojson`) | Zona horaria (`tzname`) y coordenadas de cada aeropuerto | Script | Responde |
| Registro de aviones de la FAA (`ReleasableAircraft.zip`) | Edad, fabricante y modelo por matrícula | Manual (Akamai bloquea `curl`) | Bajado por el usuario. Trae `MASTER`, `DEREG`, `ACFTREF`, `ENGINE` y otros, al 2026-12-11. Está en `data/raw/faa_registro/` |
| Avisos de la FAA ATCSCC (*Ground Delay Programs*, *Ground Stops*) | Restricciones de tráfico en origen y destino | Script, por confirmar | El sitio responde a pedidos automáticos. **Falta confirmar** que el archivo histórico 2022–2026 sea consultable y parseable |
| Feriados de EE.UU. | Cercanía a feriados | Paquete `holidays` | — |

### 3.2 Recorte

- **Período:** 2022-01 a 2026-09 (57 meses, alrededor de 32 millones de vuelos en todo el país).
- **Aeropuertos de origen del target:** los 30 con más salidas en **2022–2024** (solo entrenamiento, para no usar información posterior). En septiembre de 2026 los 30 principales concentraban el 65% de las salidas.
- **La cadena del avión y la congestión de destino usan todos los vuelos del país**, no solo los del recorte.
- Volumen estimado de vuelos a predecir: 13 millones en 2022–2024, 4,4 millones en 2025 y 3,3 millones en 2026.

### 3.3 Almacenamiento

- Cada mes del BTS se convierte a parquet con solo las columnas necesarias. Se borran el CSV y el zip.
- Restricciones de la máquina: 17 GB de RAM y unos 36 GB libres en disco. La carpeta está en iCloud Drive: hay que vigilar el volumen sincronizado. Si molesta, `data/` se mueve fuera de iCloud con un enlace simbólico.
- Motor de datos: **polars**, por los cruces por tiempo (`join_asof`) y el volumen.

## 4. Regla de corte y features

### 4.1 Regla de corte (invariante del proyecto)

Para cada vuelo, **T = salida programada (en UTC) − 2 horas**. Una feature solo puede depender de eventos ocurridos **antes de T**. Los horarios del BTS están en hora local de cada aeropuerto y vienen en formato `hhmm` (con `2400`): se convierten a UTC con la zona horaria de IEM antes de cualquier comparación.

### 4.2 Bloques de features

| Bloque | Features | Disponible en T porque… |
|---|---|---|
| **Programación** | Aerolínea, origen, destino, ruta, hora local programada, día de la semana, mes, distancia, duración programada, días al feriado más cercano | Está en el itinerario |
| **Avión que llega** (matrícula, tramo anterior del mismo avión) | Si el tramo anterior **salió antes de T**: su demora de salida. Si **aterrizó antes de T**: su demora de llegada. Si su salida programada ya pasó y **no salió**: demora mínima conocida = T − salida programada. Si fue **cancelado** antes de T. Margen programado entre su llegada y nuestra salida. Número de tramos del avión en el día | Solo se usan tiempos reales anteriores a T |
| **Congestión** | En origen y en destino, para vuelos con salida programada en [T − 2 h, T): demora media conocida, % demorados, % cancelados. Vuelos programados en la franja de nuestra salida | Ventana cerrada antes de T |
| **Aerolínea hoy** | % de la red de la aerolínea demorada y cancelada hasta T | Ídem |
| **Clima** | Último METAR anterior a T en origen y en destino: visibilidad, techo de nubes, viento, ráfagas, precipitación, tormenta o nieve | Observación publicada antes de T (no es pronóstico) |
| **Avión (registro FAA)** | Edad, fabricante y modelo, cantidad de asientos | Dato estático. Se usa `MASTER` + `DEREG` para cubrir aviones dados de baja después de 2022 |
| **Históricas** | Tasas de cancelación y de demora por ruta y por aerolínea × origen × hora | Calculadas **solo con los años de entrenamiento de cada pliegue** |
| **Avisos FAA** (si se confirma la fuente) | GDP o *Ground Stop* activo en origen o destino en T | Aviso emitido antes de T |

### 4.3 Prohibidas como feature

La demora real del propio vuelo (`DepDelay`, `ArrDelay` y derivadas), `TaxiOut`, `TaxiIn`, `WheelsOff`, `WheelsOn`, `AirTime`, `ActualElapsedTime`, las columnas de causa (`CarrierDelay`, `WeatherDelay`, `NASDelay`, `SecurityDelay`, `LateAircraftDelay`), `CancellationCode` y las columnas de desvío (`Div*`). Las causas y el código de cancelación **sí** se usan en el EDA.

### 4.4 Test anti-*leakage* (automatizado, en `tests/`)

1. **Perturbación:** si se altera cualquier evento posterior a T (horarios reales, cancelaciones, METAR), las features del vuelo no cambian.
2. **Corte exacto:** para casos sintéticos con eventos justo antes y justo después de T, solo entran los anteriores.
3. **Prohibidas:** ninguna columna de §4.3 llega a la matriz de features.

Además, cuando las features estén listas, **Gemini (`agy`) hace una auditoría independiente de *leakage*** sobre el código de features.

## 5. Partición y evaluación

### 5.1 Partición temporal

| Uso | Entrena | Evalúa |
|---|---|---|
| Pliegue 1 (selección) | 2022–2023 | 2024 |
| Pliegue 2 (selección) | 2022–2024 | 2025 |
| Modelo final | 2022–2025 | **Prueba: 2026-01 a 2026-09, mirada una sola vez** |

Cualquier mirada adicional a la prueba se registra en `ESTADO.md` como tal (lección del tenis: tres miradas la dejaron inservible).

### 5.2 Métricas

- **Principal (por modelo): log-loss.** Las probabilidades se usan para decidir y combinar, así que tienen que estar calibradas.
- **Secundarias:** PR-AUC (el positivo es minoritario en los dos modelos), ROC-AUC y curva de calibración.
- **De negocio:** con un umbral elegido en validación, precisión y cobertura de las alertas. Por ejemplo, "de cada 10 alertas de demora, k son reales, y se anticipa el x% de las demoras".
- **Análisis específico de cancelaciones:** PR-AUC del modelo C contra la tasa base, por causa de cancelación (código A/B/C, solo para evaluar) y en días de cancelación masiva frente a días normales.

### 5.3 Baselines

- **Baseline de cada modelo:** la tasa histórica por aerolínea × origen × franja horaria × mes, calculada con el entrenamiento del pliegue. Es lo que la aerolínea sabe con solo mirar el itinerario.
- **Referencia de regla simple (modelo D):** "el avión que llega viene demorado más de 15 minutos".

## 6. Modelado

### 6.1 Selección por bloques de información (ablación)

Lección del tenis y de TP3: perseguir información nueva, no modelos nuevos. Para C y para D, en este orden:

1. Baseline.
2. \+ Programación.
3. \+ Avión que llega.
4. \+ Congestión y aerolínea hoy.
5. \+ Clima.
6. \+ Avión (registro FAA).
7. \+ Avisos FAA (si la fuente se confirma).

Con el mejor conjunto de features se comparan los algoritmos.

### 6.2 Algoritmos

- **Regresión logística** (referencia interpretable; categóricas con *target encoding* dentro del pliegue).
- **LightGBM** y **CatBoost** (CatBoost por las categóricas de alta cardinalidad, como la ruta).
- **TabPFN-4 vía API** (`tabpfn-client`), a pedido del usuario:
  - Límites verificados el 2026-12-13 en `docs.priorlabs.ai`: hasta 10 millones de filas de entrenamiento y 1 millón de filas de predicción por pedido (el cliente parte lotes más grandes); cuota gratuita de 5 millones de *tokens* por día (20 millones por mes los primeros 14 días, después 5 millones), con un mínimo de 10.000 *tokens* por operación. El costo depende de las filas de entrenamiento y predicción, las columnas y `n_estimators`.
  - **Presupuesto del usuario: 40 millones de *tokens* utilizables en un mismo día** (dato del usuario, 2026-12-13). No se sabe aún cuántos *tokens* cuesta un pliegue: **antes de cada corrida se estima el costo con `estimate_cost()`**. Si un pliegue completo no entra en la cuota, se evalúa con una submuestra estratificada, y LightGBM se compara con la misma submuestra (como en el experimento #13 del tenis).
  - Autenticación: el usuario configura `TABPFN_TOKEN` como variable de entorno. El token nunca se escribe en el código, en el chat ni en `ESTADO.md`.
  - **Riesgo de reproducibilidad:** si TabPFN gana, el modelo final depende de un servicio externo. Hay que fijar la versión del modelo en el script y declararlo en las limitaciones.
- **Calibración** (isotónica o Platt) si la curva de validación lo pide. **SHAP** para explicar el modelo final.
- Con 13 millones de filas, la selección se hace sobre una submuestra estratificada por mes y aeropuerto. El modelo final se entrena con todo.

### 6.3 Criterio GO/NO-GO (fijado antes de correr)

Un experimento es **GO** si mejora la log-loss del mejor vigente **en los dos pliegues** y la mejora relativa media es **≥ 0,1%**. Si no, es **NO-GO**, y se registra igual. Entre candidatos a menos de 0,1% gana el más simple. El criterio se aplica por separado a C y a D. Cada experimento se numera en `ESTADO.md`.

## 7. Entregables y estructura

```
Final Predictivo Vuelos/
├── ESTADO.md               bitácora: estado, experimentos GO/NO-GO, próximos pasos
├── docs/spec_diseno.md     este documento
├── src/                    descarga, conversión, cruce, features, modelado
│   ├── entrenar_modelo_final.py   (consigna: entrena y guarda C y D)
│   └── aplicar_modelo.py          (consigna: aplica a la prueba)
├── tests/                  tests anti-leakage
├── data/raw/{bts,clima,faa_registro}, data/processed/
├── notebooks/              EDA, modelado, evaluación final
├── reports/ (+ figuras/)   reportes por etapa
├── models/
└── presentacion/           guion y figuras para Canva
```

- **Presentación:** en **Canva** (conector disponible), formato ITBA, de 15 minutos como máximo, con las secciones de la consigna: caso de negocio, dataset, EDA, evaluación, baseline, selección de modelos, modelo final, limitaciones y conclusiones. Más un anexo.
- **Entorno:** un `.venv` propio con `requirements.txt` (polars, pyarrow, pandas, lightgbm, catboost, scikit-learn, shap, holidays, tabpfn-client).

## 8. Riesgos y limitaciones conocidas

1. **Momento de la cancelación:** el BTS no dice cuándo se decidió una cancelación. Parte del acierto del modelo C puede ser "predecir lo que la aerolínea ya sabía". Va en las limitaciones, con el análisis por días masivos.
2. El 12,5% de los cancelados no tiene matrícula: no tienen features de "avión que llega". Se imputa con un indicador de faltante.
3. **El clima es observado, no pronóstico:** es válido porque está disponible en T, pero no anticipa el clima a la hora de la salida.
4. La cadena del avión cruza la medianoche y los cortes de mes: el cálculo usa una ventana de 24 horas hacia atrás y un día de solapamiento entre meses.
5. **Descarga lenta del BTS:** unas 3 horas en total. El script se puede reanudar y se deja corriendo.
6. **TabPFN por API:** cuota diaria y dependencia de un servicio externo (ver §6.2).
7. **Fuente de avisos FAA sin confirmar:** si no sirve, el bloque 7 se elimina sin afectar el resto.

## 9. Fuera de alcance

- Predecir los minutos de demora (regresión) o la demora de llegada.
- Pronósticos meteorológicos históricos (TAF): solo si sobra tiempo, como experimento extra.
- Una aplicación en producción: el "cómo funcionaría en producción" se describe en la presentación.
