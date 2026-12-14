# ¿Sale a horario? Predicción de cancelaciones y demoras de vuelos 2 horas antes de la salida

Final individual de Análisis Predictivo (82.05), ITBA, diciembre de 2026 · Máximo Lladhon.

Dos horas antes de cada vuelo que sale de los 30 aeropuertos con más tráfico de EE.UU., el proyecto estima dos probabilidades para el centro de operaciones de la aerolínea:

- **C:** que el vuelo **se cancele**;
- **D:** que, **si sale, salga con 15 minutos o más de demora**.

Solo usa información disponible en ese momento: dónde está el avión que va a hacer el vuelo, la congestión del aeropuerto, el clima observado y los avisos de tráfico de la FAA. Se trabajó con 19,8 M vuelos de enero de 2022 a mayo de 2026.

## Resultados

Prueba: enero a mayo de 2026 (1,78 M vuelos), **mirada una sola vez**.

| | Baseline (itinerario) | Modelo final | Mejora |
|---|---|---|---|
| **D** · log-loss | 0,4921 | **0,3617** | −26,5% |
| D · PR-AUC / ROC-AUC | 0,342 / 0,661 | **0,694 / 0,835** | |
| **C** · log-loss | 0,0664 | **0,0361** | −45,6% |
| C · PR-AUC / ROC-AUC | 0,024 / 0,687 | **0,528 / 0,939** | |

- **Intervalos de confianza:** IC95 de la diferencia de log-loss, con *bootstrap* por días: D [−0,137; −0,124], C [−0,045; −0,019]. Ninguno toca el cero.
- **Negocio:** con alerta si P ≥ 0,5, de cada 10 alertas de demora casi 8 son reales (precisión 77%, cobertura 47%). El 10% de vuelos más riesgoso concentra el 83% de las cancelaciones.
- **Modelo final:** D = TabPFN-4 (contexto de 500 mil vuelos). C = promedio de TabPFN-4 y LightGBM (4 M vuelos). Entrenado con 2022–2025.

Detalle completo en [`reports/evaluacion_prueba.md`](reports/evaluacion_prueba.md).

## Estructura

```
├── src/                     Descarga, features, experimentos, modelo final y evaluación
├── tests/                   Tests anti-leakage (pytest)
├── notebooks/               01 datos y features · 02 EDA · 03 modelado · 04 evaluación final
├── reports/                 Resultados: EDA, experimentos, evaluación, auditoría de leakage, figuras y logs
├── models/config_final.json Configuración del modelo final (los .joblib no se versionan)
├── docs/                    Spec de diseño, plan de adquisición, guía de estudio
├── presentacion/            Guion oral, PDF de la presentación y piezas del tablero
├── data/                    Datos crudos y procesados (no se versionan: se regeneran)
└── requirements.txt
```

## Cómo reproducirlo

Todos los comandos se corren desde la raíz del proyecto. Se usó Python 3.13.

### 1. Entorno

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m ipykernel install --user --name final-vuelos
```

### 2. Datos

**Paso manual:** el sitio de la FAA bloquea las descargas automáticas. Baja a mano el registro de aviones (`ReleasableAircraft.zip`, de la página *Aircraft Registration Database Download* de la FAA) y guárdalo en `data/raw/faa_registro/ReleasableAircraft.zip`.

Después, en este orden:

```bash
.venv/bin/python src/descargar_bts_espejo.py
.venv/bin/python src/descargar_aeropuertos.py
.venv/bin/python src/seleccionar_aeropuertos.py
.venv/bin/python src/descargar_clima.py
.venv/bin/python src/descargar_avisos_faa.py
.venv/bin/python src/procesar_registro_faa.py
```

| Script | Qué hace |
|---|---|
| `descargar_bts_espejo.py` | Vuelos del BTS, mes a mes, desde el espejo de Hugging Face. Se puede reanudar. |
| `descargar_aeropuertos.py` | Zona horaria y estación meteorológica de cada aeropuerto. |
| `seleccionar_aeropuertos.py` | Los 30 aeropuertos con más salidas en 2022–2024. |
| `descargar_clima.py` | METAR horario del IEM, una estación por vez (el servidor rechaza pedidos en paralelo). |
| `descargar_avisos_faa.py` | Avisos de Ground Stop y Ground Delay Program de la FAA, un pedido por día. |
| `procesar_registro_faa.py` | Tabla de aviones por matrícula, sin datos de los dueños. |

### 3. Features y tests

```bash
.venv/bin/python src/construir_features.py
```

```bash
.venv/bin/python -m pytest
```

Las features se calculan con corte 2 horas antes de cada salida. Los tests verifican que ningún evento posterior al corte cambie una feature.

### 4. EDA y selección de modelos

```bash
.venv/bin/python src/eda.py
.venv/bin/python src/experimentos.py ablacion D
.venv/bin/python src/experimentos.py ablacion C
.venv/bin/python src/experimentos.py resumen
.venv/bin/python src/figuras_modelado.py
```

Cada experimento se agrega a `reports/experimentos.csv`. Las comparaciones con TabPFN están en `src/experimento_tabpfn.py`: conviene correrlo primero con `--solo-costo` para estimar los créditos.

### 5. Modelo final y prueba

```bash
.venv/bin/python src/entrenar_modelo_final.py
.venv/bin/python src/aplicar_modelo.py
.venv/bin/python src/evaluar_prueba.py
.venv/bin/python src/vuelo_protagonista.py
```

> ⚠️ **`aplicar_modelo.py` consume unos 17 M créditos de la API de TabPFN.** Las predicciones de la prueba ya están calculadas: no hace falta volver a correrlo para evaluar.

### 6. Notebooks

```bash
.venv/bin/python notebooks/generar_notebooks.py
```

```bash
.venv/bin/jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=final-vuelos notebooks/0*.ipynb
```

El generador reescribe las cuatro notebooks sin salidas: siempre hay que ejecutarlas después. La 04 no llama a TabPFN.

### Token de TabPFN

Los scripts que usan TabPFN leen el token de la variable de entorno `TABPFN_TOKEN` o del archivo `~/.tabpfn_token`. El token nunca va dentro del proyecto.

## Metodología en breve

- **Regla de corte:** T = salida programada (en UTC) − 2 horas. Ninguna feature usa eventos posteriores a T. La marca de cancelado de otros vuelos nunca se usa, porque el BTS no dice cuándo se decidió.
- **Dos modelos encadenados:** P(cancelado) = C; P(demorado) = (1 − C) · D; P(a tiempo) = (1 − C) · (1 − D).
- **Partición *walk-forward*:** entrena 2022–2023 y valida 2024; entrena 2022–2024 y valida 2025; el modelo final entrena 2022–2025 y se prueba en enero–mayo de 2026.
- **Métrica principal:** log-loss. Secundarias: PR-AUC, ROC-AUC, Brier, calibración y pseudo-R² de McFadden.
- **Baseline:** tasa histórica por aerolínea × origen × hora × mes.
- **Criterio GO/NO-GO, fijado antes de correr:** un cambio entra solo si mejora la log-loss en los dos pliegues y la mejora media es de al menos 0,1%.
- **Auditoría de leakage:** revisión propia, 27 tests y una auditoría independiente con Gemini ([`reports/auditoria_leakage_gemini.md`](reports/auditoria_leakage_gemini.md)).

## Fuentes de datos

| Fuente | Uso | Acceso |
|---|---|---|
| BTS *Reporting Carrier On-Time Performance* | Vuelos, demoras, cancelaciones y matrícula | Espejo de Hugging Face [`rwcitek/bts`](https://huggingface.co/datasets/rwcitek/bts), copia de terceros de los archivos mensuales del BTS |
| METAR / ASOS del Iowa Environmental Mesonet | Clima horario por aeropuerto | [mesonet.agron.iastate.edu](https://mesonet.agron.iastate.edu/request/download.phtml) |
| Registro de aviones de la FAA | Edad, modelo y asientos | Descarga manual (`ReleasableAircraft.zip`) |
| Avisos de la FAA (ATCSCC) | Ground Stops y Ground Delay Programs | Lista diaria en [fly.faa.gov/adv/adv_list](https://www.fly.faa.gov/adv/adv_list) |
| Feriados de EE.UU. | Días al feriado más cercano | Paquete `holidays` |

## Limitaciones

- **Cadenas del avión inconsistentes:** el BTS registra el avión que terminó volando, no el planificado. Se excluyen del modelado (3–4% de los vuelos, 31–40% de las cancelaciones), así que la métrica de C se mide sin ellas.
- **Momento de la cancelación:** el BTS no dice cuándo se decidió. Parte del acierto de C podría ser anticipar decisiones que la aerolínea ya había tomado.
- **Clima observado, no pronóstico.**
- **Calibración de C:** subestima en 2026 (predice 1,05%, pasa 1,27%), porque 2026 tuvo más cancelaciones que 2025.
- **TabPFN por API:** depende de un servicio externo con costo por uso. Hay un LightGBM local de respaldo que pierde muy poco (D: 0,3628 contra 0,3617).

## Documentación

- [`docs/spec_diseno.md`](docs/spec_diseno.md): diseño del proyecto y sus decisiones.
- [`docs/guia_de_estudio.md`](docs/guia_de_estudio.md): explicación completa, glosario y preguntas frecuentes.
- [`presentacion/guion_oral.md`](presentacion/guion_oral.md): guion de la exposición con tiempos.
- [`presentacion/sale_a_horario_final.pdf`](presentacion/sale_a_horario_final.pdf): la presentación.
