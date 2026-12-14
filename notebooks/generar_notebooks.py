"""Genera las notebooks explicativas del proyecto (01 datos, 02 EDA, 03 modelado, 04 evaluación).

Las notebooks leen los datos procesados y los resultados ya calculados: se ejecutan en pocos minutos.
Uso (desde la raíz del proyecto):
  .venv/bin/python notebooks/generar_notebooks.py        (las cuatro; o solo algunas: ... generar_notebooks.py 04)
  .venv/bin/jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=final-vuelos notebooks/0*.ipynb
"""
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

DIR_NOTEBOOKS = Path(__file__).resolve().parent

PREAMBULO = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path('..', 'src').resolve()))
import polars as pl
from IPython.display import Image, Markdown, display

pl.Config.set_tbl_rows(40)
pl.Config.set_fmt_str_lengths(90)
pl.Config.set_tbl_width_chars(160)
DIR_FIGURAS = Path('..', 'reports', 'figuras')'''


def md(texto: str):
    return new_markdown_cell(texto.strip())


def code(texto: str):
    return new_code_cell(texto.strip())


def guardar(nombre: str, celdas: list) -> None:
    cuaderno = new_notebook(cells=celdas)
    cuaderno.metadata['kernelspec'] = {'name': 'final-vuelos', 'display_name': 'Final Predictivo Vuelos', 'language': 'python'}
    nbformat.write(cuaderno, DIR_NOTEBOOKS / nombre)
    print(f'{nombre}: {len(celdas)} celdas')


# ---------------------------------------------------------------------------------------------------------------
# 01 · Datos y features
# ---------------------------------------------------------------------------------------------------------------
def notebook_datos() -> list:
    return [
        md('''
# 01 · Datos y features: qué sabemos 2 horas antes de cada vuelo

**Pregunta del proyecto:** dos horas antes de la salida programada de un vuelo, ¿cuál es la probabilidad de que se **cancele** (modelo C) y, si sale, de que salga con **15 minutos o más de demora** (modelo D)?

Esta notebook muestra de dónde salen los datos, cómo se construyen las features respetando **la regla de las 2 horas** y qué trampas de *leakage* encontramos en el camino.
'''),
        code(PREAMBULO),
        md('''
## 1. Las cuatro fuentes

| Fuente | Qué aporta | Cómo se obtuvo |
|---|---|---|
| **BTS On-Time Performance** | cada vuelo de las aerolíneas de EE.UU.: horarios, demoras, cancelaciones, matrícula del avión | archivos mensuales (espejo en Hugging Face del sitio del BTS) — `src/descargar_bts_espejo.py` |
| **METAR (Iowa Environmental Mesonet)** | clima observado hora a hora en cada aeropuerto | un pedido por estación — `src/descargar_clima.py` |
| **Registro de aviones de la FAA** | año de fabricación, modelo y asientos de cada matrícula | descarga manual del zip — `src/procesar_registro_faa.py` |
| **Avisos de la FAA (ATCSCC)** | *Ground Stops* y *Ground Delay Programs* con hora de envío | scraping de la lista diaria — `src/descargar_avisos_faa.py` |
'''),
        code('''
from config import DIR_BTS_PARQUET, RUTA_AVIONES, RUTA_CLIMA, RUTA_AEROPUERTOS_PRINCIPALES, DATA_PROCESSED

vuelos = pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
(vuelos.group_by(pl.col('FlightDate').dt.year().alias('anio'))
 .agg(pl.len().alias('vuelos'),
      (pl.col('Cancelled').mean() * 100).round(2).alias('pct_cancelados'),
      ((pl.col('DepDelay') >= 15).mean() * 100).round(1).alias('pct_demora_15'))
 .sort('anio').collect())
'''),
        code('''
clima = pl.scan_parquet(RUTA_CLIMA)
display(clima.select(pl.len().alias('reportes_metar'), pl.col('estacion').n_unique().alias('estaciones'),
                     pl.col('momento_utc').min().alias('desde'), pl.col('momento_utc').max().alias('hasta')).collect())
display(pl.read_parquet(RUTA_AVIONES).group_by('fuente').len().rename({'len': 'aviones'}))
avisos = pl.read_parquet(DATA_PROCESSED / 'avisos_faa.parquet')
avisos.group_by('titulo').len().sort('len', descending=True).head(8)
'''),
        md('''
## 2. El recorte: 30 aeropuertos de origen

Se predicen los vuelos que **salen** de los 30 aeropuertos con más salidas en 2022–2024 (solo años de entrenamiento, para no usar información futura al elegirlos). Para reconstruir la cadena de cada avión y la congestión se usan **todos** los vuelos del país.
'''),
        code('''
principales = pl.read_csv(RUTA_AEROPUERTOS_PRINCIPALES)
print(', '.join(principales['Origin']))
total = vuelos.select(pl.len()).collect().item()
desde_principales = vuelos.filter(pl.col('Origin').is_in(principales['Origin'].to_list())).select(pl.len()).collect().item()
print(f'{desde_principales:,} de {total:,} vuelos ({desde_principales / total:.0%}) salen de esos 30 aeropuertos')
'''),
        md('''
## 3. La regla de las 2 horas

Para cada vuelo se define el **corte** `T = salida programada (UTC) − 2 horas`. **Una feature solo puede usar eventos ocurridos antes de T.**

- Los horarios del BTS vienen en hora local de cada aeropuerto: se pasan a UTC con la zona horaria de cada uno (IEM).
- Los tiempos reales (cuándo salió o aterrizó otro vuelo) solo se usan si ocurrieron antes de T.
- El METAR se exige observado 5 minutos antes de T (se publica con unos minutos de demora).

### Ejemplo: el estado del avión que llega, visto en el corte

Un avión hace ATL → ORD (sale 10:00, llega 12:00) y después nuestro vuelo ORD → DEN (sale 14:00, corte a las 12:00). Según qué pasó con el tramo anterior, en el corte se sabe cosas distintas:
'''),
        code('''
from datetime import date
from features import features_avion_que_llega, preparar_vuelos

AEROPUERTOS = pl.DataFrame({'codigo_bts': ['ATL', 'ORD', 'DEN'], 'estacion_iem': ['ATL', 'ORD', 'DEN'], 'tzname': ['UTC'] * 3})


def vuelo(cola, origen, destino, hhmm, duracion, demora_salida, demora_llegada, cancelado=0):
    return {'FlightDate': date(2024, 7, 10), 'Reporting_Airline': 'AA', 'Tail_Number': cola, 'Origin': origen,
            'Dest': destino, 'CRSDepTime': hhmm, 'CRSElapsedTime': float(duracion), 'DepDelay': demora_salida,
            'ArrDelay': demora_llegada, 'Cancelled': cancelado}


def estado_en_el_corte(demora_salida_previo, demora_llegada_previo, cancelado=0):
    filas = [vuelo('N1', 'ATL', 'ORD', 1000, 120, demora_salida_previo, demora_llegada_previo, cancelado),
             vuelo('N1', 'ORD', 'DEN', 1400, 150, 0.0, 0.0)]
    vuelos_ejemplo = preparar_vuelos(pl.DataFrame(filas), AEROPUERTOS)
    features = features_avion_que_llega(vuelos_ejemplo)
    objetivo = vuelos_ejemplo.filter(pl.col('Origin') == 'ORD')['id_vuelo'][0]
    return features.filter(pl.col('id_vuelo') == objetivo).select('previo_estado', 'previo_atraso_conocido', 'previo_margen_programado').row(0)


escenarios = {
    'Salió y aterrizó antes (−10 min)': (-5.0, -10.0, 0),
    'Salió 10:30, todavía vuela en el corte': (30.0, 25.0, 0),
    'Debía salir 10:00 y a las 12:00 no salió (demora real 150)': (150.0, 150.0, 0),
    'Mismo caso pero la demora real fue 400': (400.0, 400.0, 0),
    'Se canceló (el BTS no dice cuándo)': (None, None, 1),
}
pl.DataFrame([{'escenario': nombre, **dict(zip(['estado', 'atraso_conocido_min', 'margen_programado_min'], estado_en_el_corte(*valores)))}
              for nombre, valores in escenarios.items()])
'''),
        md('''
**Cómo se lee:** en los dos casos de "no salió", el modelo ve lo mismo (120 minutos de atraso conocido) aunque después la demora real haya sido de 150 o de 400: **lo posterior al corte no entra**. Y un vuelo cancelado se ve igual que uno demorado en tierra: no usamos la marca de cancelado de otros vuelos porque no sabemos cuándo se decidió.

## 4. Bloques de features
'''),
        code('''
from modelado import BLOQUES

pl.DataFrame({'bloque': list(BLOQUES), 'cantidad': [len(c) for c in BLOQUES.values()],
              'features': [', '.join(c) for c in BLOQUES.values()]})
'''),
        md('''
`historicas` son tasas de cancelación o demora por grupo (aerolínea × origen × hora × mes, ruta, aerolínea × origen), calculadas **solo con datos de entrenamiento** y fuera de pliegue (cada vuelo recibe tasas calculadas sin él). Se arman en el modelado, no acá.

## 5. Las trampas de *leakage* que encontramos

### 5.1 Matrícula vacía = cancelado
'''),
        code('''
lista_principales = principales['Origin'].to_list()
(vuelos.filter(pl.col('Origin').is_in(lista_principales))
 .group_by(pl.col('Tail_Number').is_null().alias('sin_matricula'))
 .agg(pl.len().alias('vuelos'), (pl.col('Cancelled').mean() * 100).round(1).alias('pct_cancelados'))
 .collect())
'''),
        md('''
El BTS solo deja la matrícula vacía en vuelos cancelados: su ausencia **revela el resultado**. Esos vuelos se excluyen.

### 5.2 Cadenas del avión inconsistentes

Si el tramo anterior del avión **no termina en nuestro aeropuerto** o **llega después de nuestra salida**, es porque hubo un cambio de avión o una cancelación, que el BTS registra *después* de ocurridos.
'''),
        code('''
features = pl.scan_parquet(DATA_PROCESSED / 'features' / '*.parquet')
(features.group_by(pl.col('FlightDate').dt.year().alias('anio'))
 .agg((pl.col('cadena_inconsistente').mean() * 100).round(1).alias('pct_vuelos_inconsistentes'),
      (pl.col('objetivo_cancelado').filter(pl.col('cadena_inconsistente')).sum()
       / pl.col('objetivo_cancelado').sum() * 100).round(1).alias('pct_de_las_cancelaciones'))
 .sort('anio').collect())
'''),
        md('''
Son el 3–4% de los vuelos pero el **31–40% de las cancelaciones**: con ellos, el modelo de cancelación se vería artificialmente bueno. Se excluyen del modelado (limitación documentada).

### 5.3 Otras correcciones
- **`tramos_del_dia`** (cuántos tramos vuela el avión en el día) cuenta tramos *posteriores*: fuera del modelo.
- **`previo_conecta`**: artefacto de cambios de avión, fuera.
- **Tasas históricas con el propio target**: pasan a calcularse fuera de pliegue.
- **`salida_real` miraba la marca de cancelado**: corregido (un vuelo que salió del gate y después se canceló, salió).

### 5.4 Auditoría independiente (Gemini, otro laboratorio)
'''),
        code('''
print(Path('..', 'reports', 'auditoria_leakage_gemini.md').read_text(encoding='utf-8')[:3000])
'''),
        md('''
## 6. Los tests anti-*leakage*
Cada test cambia un evento **posterior** al corte y verifica que las features no cambien.
'''),
        code('''
import subprocess

resultado = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--color=no'], capture_output=True, text=True, cwd=Path('..').resolve())
print(resultado.stdout[-600:])
'''),
        md('''
## Conclusiones

1. **Cuatro fuentes cruzadas** (vuelos, clima, aviones y avisos de tráfico) dan una base de **19 millones de vuelos** con información que el itinerario no tiene.
2. **La regla de las 2 horas** se implementa de forma estricta y está cubierta por tests automáticos: un evento posterior al corte no puede cambiar ninguna feature.
3. **El *leakage* aparece donde menos se espera**: en el formato de los datos (matrícula vacía), en cómo el BTS registra los cambios de avión (cadenas inconsistentes, 40% de las cancelaciones) y en el propio cálculo de features (tasas, tramos posteriores). Detectarlo exigió desconfiar de los resultados demasiado buenos y una revisión cruzada.
4. **Limitación que queda**: el BTS registra el avión que voló, no el planificado. Excluimos los casos detectables, no todos.
'''),
    ]


# ---------------------------------------------------------------------------------------------------------------
# 02 · EDA
# ---------------------------------------------------------------------------------------------------------------
def notebook_eda() -> list:
    def hipotesis(titulo: str, pregunta: str, codigo: str, figura: str, lectura: str) -> list:
        return [md(f'## {titulo}\n\n**Pregunta:** {pregunta}'), code(codigo),
                code(f"Image(DIR_FIGURAS / '{figura}', width=900)"), md(f'**Lectura:** {lectura}')]

    celdas = [
        md('''
# 02 · Análisis exploratorio: ¿qué anticipa una demora o una cancelación?

Población: los vuelos que salen de los 30 aeropuertos (2022-01 a 2026-05), **la misma del modelado** (sin cadenas del avión inconsistentes). Cada sección plantea una hipótesis, la mide y muestra la figura que va a la presentación (`src/eda.py`).
'''),
        code(PREAMBULO + '''
from eda import vuelos_con_features

datos = vuelos_con_features()


def tasas_por(columna_o_expresion):
    return (datos.group_by(columna_o_expresion)
            .agg(pl.len().alias('vuelos'),
                 (pl.col('objetivo_demorado').mean() * 100).round(1).alias('pct_demorados'),
                 (pl.col('objetivo_cancelado').mean() * 100).round(2).alias('pct_cancelados'))
            .collect())'''),
    ]
    celdas += hipotesis(
        'H1 · Hay estacionalidad y años atípicos', '¿cambian las tasas mes a mes?',
        "tasas_por(pl.col('FlightDate').dt.truncate('1mo').alias('mes')).sort('mes').tail(12)",
        '01_tasas_por_mes.png',
        'la demora oscila entre 13% y 30% según el mes (picos en verano y fiestas); las cancelaciones tienen picos puntuales (enero de 2022, tormentas de invierno). Por eso la validación es temporal.')
    celdas += hipotesis(
        'H2 · La demora se acumula durante el día', '¿salir tarde es más riesgoso?',
        "tasas_por('hora_local').filter(pl.col('hora_local').is_between(5, 23)).sort('hora_local')",
        '02_demora_por_hora.png',
        'de 8% a las 6 h a 31% a las 19 h: las demoras se propagan de un vuelo al siguiente a lo largo del día.')
    celdas += hipotesis(
        'H3 · El avión que llega es la señal más fuerte', '¿dónde está, 2 horas antes, el avión que va a hacer el vuelo?',
        "tasas_por('previo_estado').sort('pct_demorados', descending=True)",
        '03_estado_del_avion.png',
        'si el avión "debía salir y no salió", el 81% de los vuelos sale demorado y el 10% se cancela; si ya aterrizó, 13% y 0,5%. Es la hipótesis central del proyecto.')
    celdas += hipotesis(
        'H3b · Cuanto más atraso trae, más probable la demora', '¿la relación es monótona?',
        "tasas_por(pl.col('previo_atraso_conocido').cut([0, 15, 30, 45, 60, 90, 120, 180]).alias('tramo')).sort('tramo')",
        '04_atraso_conocido.png',
        'sube hasta ~58% entre 45 y 90 minutos y después baja: con atrasos muy grandes la aerolínea suele cambiar de avión o cancelar. Relación no lineal → conviene un modelo de árboles o similar.')
    celdas += [md('## H4 · La mayor parte de la demora se hereda'), code("Image(DIR_FIGURAS / '05_causas_demora.png', width=900)"),
               md('**Lectura:** según las causas que reporta el BTS, el 39% de los minutos de demora viene del avión que llega tarde. Las causas son solo para el EDA: se conocen después del vuelo y nunca entran al modelo.')]
    celdas += hipotesis(
        'H5 · El clima en el origen importa', '¿tormenta, nieve, baja visibilidad?',
        "tasas_por(pl.col('origen_clima_tormenta').fill_null(False).alias('tormenta_en_origen'))",
        '06_clima.png',
        'con tormenta, 61% de demora y 6% de cancelación; con nieve, 7% de cancelación. Señal fuerte pero poco frecuente.')
    celdas += hipotesis(
        'H6 · La congestión del aeropuerto anticipa demoras', '¿cuántos vuelos debían salir y todavía no salieron?',
        "tasas_por(pl.col('origen_pendientes_2h').cut([-1, 0, 2, 5, 10, 20]).alias('pendientes')).sort('pendientes')",
        '09_congestion.png',
        'con más de 20 vuelos pendientes en el origen, la demora llega a 64%. Es información pública en el corte.')
    celdas += hipotesis(
        'H7 · Los avisos de tráfico de la FAA', '¿un Ground Stop o GDP anunciado anticipa problemas?',
        "tasas_por(((pl.col('origen_avisos_ground_stop_6h') + pl.col('origen_avisos_gdp_6h') + pl.col('destino_avisos_ground_stop_6h') + pl.col('destino_avisos_gdp_6h')) > 0).alias('hay_aviso'))",
        '10_avisos_faa.png',
        'con aviso, 48% de demora y 4,2% de cancelación (contra 19% y 0,6%). Fuente scrapeada que el itinerario no tiene.')
    celdas += [md('## H8 · Las cancelaciones llegan en tormentas'), code(
        "(datos.group_by('FlightDate').agg((pl.col('objetivo_cancelado').mean() * 100).round(1).alias('pct_cancelados'))\n .sort('pct_cancelados', descending=True).head(5).collect())"),
        code("Image(DIR_FIGURAS / '07_cancelaciones_concentradas.png', width=900)"),
        md('**Lectura:** el 5% de los días concentra el 33% de las cancelaciones; el peor día de la serie (25 de enero de 2026) está en la prueba. Un modelo de cancelación tiene que reconocer esos días.')]
    celdas += hipotesis(
        'H9 · Diferencias entre aeropuertos', '¿hay aeropuertos más problemáticos?',
        "tasas_por('Origin').sort('pct_demorados')",
        '08_aeropuertos.png',
        'de 15% (SLC) a 28% (BWI): el aeropuerto importa, pero menos que lo que pasa ese día.')
    celdas.append(md('''
## Conclusiones del EDA

1. **Lo que más anticipa una demora es el estado del avión que llega**, visto 2 horas antes: un avión que no salió cuando debía multiplica por 6 la tasa de demora.
2. **La demora se contagia**: en el día, entre vuelos del mismo avión y en el aeropuerto (congestión).
3. **Clima y avisos de la FAA** son señales fuertes y poco frecuentes: pesan sobre todo en las cancelaciones.
4. **Las cancelaciones son eventos raros y concentrados** (0,8% de los vuelos, un tercio en el 5% de los días): conviene medirlas con log-loss y PR-AUC, no con accuracy.
5. Las relaciones no son lineales (H3b), lo que anticipa que un modelo flexible le ganará a la regresión logística.
'''))
    return celdas


# ---------------------------------------------------------------------------------------------------------------
# 03 · Modelado y selección
# ---------------------------------------------------------------------------------------------------------------
def notebook_modelado() -> list:
    return [
        md('''
# 03 · Modelado: de un baseline a TabPFN, con criterios fijados de antemano

Resultados de `src/experimentos.py` y `src/experimento_tabpfn.py` (cada corrida queda en `reports/experimentos.csv`).
'''),
        code(PREAMBULO + '''
import json
import math

experimentos = pl.read_csv(Path('..', 'reports', 'experimentos.csv'))
ajuste = pl.read_csv(Path('..', 'reports', 'experimentos_ajuste.csv'))
print(experimentos.group_by('experimento').len())'''),
        md('''
## 1. Dos modelos encadenados

- **C:** P(cancela), sobre todos los vuelos.
- **D:** P(demora ≥ 15 min | sale), sobre los vuelos que salieron.

Combinados: P(demorado) = (1 − C) · D y P(a tiempo) = (1 − C) · (1 − D). Así cancelación y demora quedan distinguibles.

## 2. Partición temporal (walk-forward)

| Uso | Entrena | Evalúa |
|---|---|---|
| Pliegue 1 | 2022–2023 | 2024 |
| Pliegue 2 | 2022–2024 | 2025 |
| Modelo final | 2022–2025 | **prueba: enero–mayo 2026, mirada una sola vez** |

## 3. Métrica: log-loss (y por qué no accuracy)

El log-loss depende de la tasa base, así que se compara contra el modelo constante (predecir siempre la tasa). El **pseudo-R² de McFadden** = 1 − log-loss / log-loss constante.
'''),
        code('''
def entropia(p):
    return -(p * math.log(p) + (1 - p) * math.log(1 - p))


features = pl.scan_parquet(Path('..', 'data', 'processed', 'features', '*.parquet')).filter(~pl.col('cadena_inconsistente'))
tasas = (features.group_by(pl.col('FlightDate').dt.year().alias('pliegue'))
         .agg(pl.col('objetivo_demorado').mean().alias('D'), pl.col('objetivo_cancelado').mean().alias('C')).collect())
ablacion = experimentos.filter(pl.col('experimento') == 'ablacion').unique(subset=['modelo', 'algoritmo', 'bloques', 'pliegue'], keep='last')
completo = 'historicas+programacion+avion_que_llega+congestion+clima+avion_faa+avisos_faa'
filas = []
for letra in ('D', 'C'):
    for pliegue in (2024, 2025):
        tasa = tasas.filter(pl.col('pliegue') == pliegue)[letra][0]
        base = ablacion.filter((pl.col('modelo') == letra) & (pl.col('pliegue') == pliegue) & (pl.col('algoritmo') == 'baseline_tasa_historica'))['log_loss'][0]
        modelo = ablacion.filter((pl.col('modelo') == letra) & (pl.col('pliegue') == pliegue) & (pl.col('bloques') == completo))['log_loss'][0]
        filas.append({'modelo': letra, 'pliegue': pliegue, 'tasa': round(tasa, 4), 'log_loss_constante': round(entropia(tasa), 4),
                      'baseline': round(base, 4), 'lightgbm_completo': round(modelo, 4),
                      'pseudo_r2_baseline': round(1 - base / entropia(tasa), 3), 'pseudo_r2_lightgbm': round(1 - modelo / entropia(tasa), 3)})
pl.DataFrame(filas)
'''),
        md('''
**Por qué no accuracy:** en cancelación, predecir siempre "no se cancela" ya tiene 99,2% de accuracy en 2025 (tasa de 0,8%). En la prueba (notebook 04) el modelo llega a 99,0% contra un piso trivial de 98,7%, aunque su PR-AUC sea 22 veces el del baseline: el accuracy queda dominado por la clase mayoritaria y no distingue un buen modelo de uno inútil.

## 4. Baseline: lo que dice el itinerario
Tasa histórica por aerolínea × origen × hora × mes, como probabilidad. Su pseudo-R² (≈0,06 en D, ≈0,02 en C) muestra que **el itinerario casi no sabe nada**: lo que importa es lo que pasa ese día.

## 5. Ablación: cuánto vale cada fuente de información

LightGBM con un algoritmo y parámetros fijos, agregando un bloque por vez. **Criterio GO/NO-GO fijado antes de correr:** un bloque entra si mejora el log-loss en los **dos** pliegues y la mejora relativa media es **≥ 0,1%**.
'''),
        code('''
ORDEN = ['historicas', 'programacion', 'avion_que_llega', 'congestion', 'clima', 'avion_faa', 'avisos_faa']


def veredicto(anterior, actual):
    mejoras = [(anterior[i] - actual[i]) / anterior[i] for i in range(2)]
    if all(m > 0 for m in mejoras) and sum(mejoras) / 2 >= 0.001:
        return 'GO'
    return 'NO-GO'


tabla = []
for letra in ('D', 'C'):
    del_modelo = ablacion.filter(pl.col('modelo') == letra)
    def perdida(algoritmo, bloques):
        fila = del_modelo.filter((pl.col('algoritmo') == algoritmo) & (pl.col('bloques') == bloques)).sort('pliegue')
        return fila['log_loss'].to_list()
    anterior = perdida('baseline_tasa_historica', 'historicas')
    tabla.append({'modelo': letra, 'paso': 'baseline', 'log_loss_2024': anterior[0], 'log_loss_2025': anterior[1], 'veredicto': '—'})
    for cantidad in range(1, len(ORDEN) + 1):
        actual = perdida('lightgbm', '+'.join(ORDEN[:cantidad]))
        tabla.append({'modelo': letra, 'paso': '+ ' + ORDEN[cantidad - 1], 'log_loss_2024': actual[0], 'log_loss_2025': actual[1],
                      'veredicto': veredicto(anterior, actual) if cantidad > 1 else '(referencia)'})
        anterior = actual
pl.DataFrame(tabla).with_columns(pl.col('log_loss_2024').round(5), pl.col('log_loss_2025').round(5))
'''),
        code("Image(DIR_FIGURAS / '13_ablacion.png', width=950)"),
        md('''
**Lectura:** el salto lo da **"avión que llega"** (−22% de log-loss en D y −21% en C, media de los dos pliegues). En D los siete bloques dan GO (el registro FAA, justo: 0,1%). En C, *programación* y *registro FAA* dan NO-GO al agregarse solos; se revisa con selección hacia atrás.

## 6. Selección hacia atrás en C
'''),
        code('''
seleccion = experimentos.filter(pl.col('experimento') == 'seleccion_bloques').select('bloques', 'pliegue', 'log_loss')
completo_c = ablacion.filter((pl.col('modelo') == 'C') & (pl.col('bloques') == completo)).select('bloques', 'pliegue', 'log_loss')
pl.concat([completo_c, seleccion]).pivot(on='pliegue', index='bloques', values='log_loss')
'''),
        md('''
**Lectura:** sacar el *registro FAA* del modelo completo mejora 2025 y empeora apenas 2024 (no aporta: queda afuera, coherente con el NO-GO de la ablación). Sacar además *programación* empeora los dos años: programación sola no suma, pero junto con el resto sí, así que **queda**. C usa 6 bloques; D, los 7.

## 7. Hiperparámetros y curva de aprendizaje (pliegue 2025)
'''),
        code('''
(ajuste.filter(pl.col('experimento').str.starts_with('ajuste') | pl.col('experimento').str.starts_with('curva'))
 .select('modelo', 'experimento', 'n_entrenamiento', pl.col('log_loss').round(5), pl.col('pr_auc').round(4)).sort('modelo', 'experimento'))
'''),
        md('''
**Lectura:** los hiperparámetros casi no mueven el resultado (±0,2% en D, ±1% en C); **más datos sí**: de 0,5 M a 4 M vuelos el log-loss baja 1,3% en D y 4,5% en C. El techo lo pone la información, no el algoritmo; por eso el LightGBM de respaldo del modelo final se entrena con 4 M.

## 8. Algoritmos con el mismo conjunto de features

Logística (con imputación, escalado y one-hot), LightGBM, CatBoost y el promedio de LightGBM y CatBoost, con 1,5 M vuelos de entrenamiento y los mismos bloques del modelo final (7 en D, 6 en C). **Esta comparación se corrió como documentación, después de elegir el modelo final**: no se usó para decidir.
'''),
        code('''
ETIQUETA_ALGORITMO = {'logistica': 'Logística', 'lightgbm': 'LightGBM', 'catboost': 'CatBoost', 'promedio_lightgbm_catboost': 'Promedio LightGBM + CatBoost'}

algoritmos = (experimentos.filter(pl.col('experimento') == 'algoritmos')
              .unique(subset=['modelo', 'algoritmo', 'pliegue'], keep='last')
              .with_columns(pl.col('algoritmo').replace_strict(ETIQUETA_ALGORITMO).alias('algoritmo')))
log_loss_por_algoritmo = (algoritmos.with_columns((pl.col('modelo') + ' ' + pl.col('pliegue').cast(pl.String)).alias('columna'))
                          .pivot(on='columna', index='algoritmo', values='log_loss')
                          .select('algoritmo', 'D 2024', 'D 2025', 'C 2024', 'C 2025'))
log_loss_por_algoritmo.with_columns(pl.exclude('algoritmo').round(5))
'''),
        code('''
def mejora_contra(referencia: str, columna: str) -> pl.Expr:
    """Mejora relativa (%) del log-loss de cada algoritmo contra el de referencia en una columna."""
    valor_referencia = pl.col(columna).filter(pl.col('algoritmo') == referencia).first()
    return (100 * (valor_referencia - pl.col(columna)) / valor_referencia).round(1).alias(columna)


columnas = ['D 2024', 'D 2025', 'C 2024', 'C 2025']
print('Mejora relativa (%) contra la logística:')
display(log_loss_por_algoritmo.select('algoritmo', *[mejora_contra('Logística', c) for c in columnas]))
print('Mejora relativa (%) contra LightGBM:')
display(log_loss_por_algoritmo.select('algoritmo', *[mejora_contra('LightGBM', c) for c in columnas]))
'''),
        md('''
**Lectura:**
- **Los árboles le ganan claramente a la logística**: LightGBM la mejora 15% en D y 6% en C (media de los dos años; el promedio de árboles, 7–12% en C). Es lo que anticipaba el EDA (relaciones no lineales, como la curva del atraso conocido).
- **En D los tres modelos de árboles empatan**: CatBoost y el promedio mejoran a LightGBM menos del 1%.
- **En C, CatBoost mejora a LightGBM 1,4–2,5% y el promedio de los dos, 3,1–3,6%**: en el evento raro, combinar modelos distintos ayuda. Como la comparación es posterior a la elección, no cambia el modelo final (TabPFN le gana a LightGBM por más margen, sección 9), pero queda como **mejora futura**: usar CatBoost o el promedio como respaldo local.
- CatBoost tarda entre 10 y 17 veces más que LightGBM (9 a 12 minutos contra 30 a 70 segundos por pliegue).

## 9. TabPFN-4 (modelo fundacional para tablas, por API)

TabPFN recibe un contexto de 500.000 vuelos (por costo de la API). Para separar el efecto del modelo del efecto de la muestra, LightGBM se entrena con **el mismo contexto** y con la muestra completa de 1,5 M, y los tres se evalúan sobre los **mismos** vuelos de validación (500 mil por pliegue, con los 7 bloques).
'''),
        code('''
tabpfn = experimentos.filter(pl.col('experimento') == 'tabpfn')
(tabpfn.filter(pl.col('n_validacion') > 400_000)
 .select('modelo', 'pliegue', 'algoritmo', 'n_entrenamiento', pl.col('log_loss').round(5), pl.col('pr_auc').round(4))
 .sort('modelo', 'pliegue', 'log_loss'))
'''),
        md('''
**Lectura:** con un tercio de los datos, TabPFN le gana a LightGBM en los dos pliegues: −0,7% en D y **−5% en C** (evento raro). Contra LightGBM con su mismo contexto de 500 mil, la ventaja es mayor (−1,5% en D, −8% en C).

### 9b. Combinaciones (200 mil vuelos de validación por pliegue)

Dos decisiones más con el mismo criterio GO/NO-GO: ¿conviene promediar TabPFN con LightGBM? Y en C, ¿TabPFN también gana con los 6 bloques elegidos?
'''),
        code('''
(tabpfn.filter(pl.col('n_validacion') < 400_000)
 .with_columns(pl.col('bloques').str.split('+').list.len().alias('cantidad_bloques'))
 .select('modelo', 'pliegue', 'cantidad_bloques', 'algoritmo', pl.col('log_loss').round(5), pl.col('pr_auc').round(4))
 .sort('modelo', 'pliegue', 'log_loss'))
'''),
        md('''
**Lectura:**
- **D:** el promedio TabPFN + LightGBM mejora 0,08% (2024) y 0,09% (2025): por debajo del umbral de 0,1% → **NO-GO**. D = TabPFN solo.
- **C (6 bloques):** TabPFN le gana a LightGBM 1,5 M por 5,4% y 4,1%; el promedio mejora a TabPFN solo 0,83% y 0,01% → media 0,42%, mejora en los dos años → **GO** (en 2025, por muy poco). C = promedio de TabPFN y LightGBM.

## 10. Configuración final
'''),
        code('''
print(Path('..', 'models', 'config_final.json').read_text(encoding='utf-8'))
'''),
        md('''
## Conclusiones del modelado

1. **La información le gana al algoritmo.** El bloque "avión que llega" explica la mayor parte de la mejora (−22% de log-loss); los hiperparámetros mueven menos del 1% y, entre modelos de árboles, las diferencias en D son menores al 1%.
2. **Los árboles le ganan a la logística** (LightGBM: 15% en D, 6% en C): las relaciones son no lineales.
3. **Criterios fijados antes de mirar resultados** (GO/NO-GO) evitan elegir por casualidad: el registro FAA en C y el promedio con LightGBM en D quedaron afuera por no superar el umbral.
4. **Modelo final:** D = TabPFN-4 solo; C = promedio de TabPFN-4 y LightGBM (6 bloques). TabPFN le gana a LightGBM con un tercio de los datos, sobre todo en cancelaciones. Su costo: depende de una API externa (reproducible: predicciones deterministas, versión v4 fijada); LightGBM queda como respaldo local.
5. **Mejora pendiente:** en C, CatBoost y el promedio LightGBM + CatBoost superan a LightGBM ≈ 3% (comparación posterior a la elección; no se usó para decidir).
6. Todo lo anterior se decidió en validación. **La prueba (enero–mayo de 2026) se mira una sola vez** en la notebook 04.
'''),
    ]


# ---------------------------------------------------------------------------------------------------------------
# 04 · Evaluación final en la prueba
# ---------------------------------------------------------------------------------------------------------------
def notebook_evaluacion() -> list:
    return [
        md('''
# 04 · Evaluación final: la única mirada a la prueba (enero–mayo de 2026)

El modelo final se eligió en validación (notebook 03) y se entrenó con 2022–2025 (`src/entrenar_modelo_final.py`). `src/aplicar_modelo.py` lo aplicó **una sola vez** a la prueba y guardó las probabilidades de cada vuelo en `data/processed/predicciones_prueba.parquet`.

Esta notebook **no vuelve a llamar a TabPFN** (cuesta ~17 M créditos de la API): lee esas predicciones y recalcula todas las métricas. Las reglas de negocio (umbral 0,5 y 10% más riesgoso) se fijaron antes de mirar la prueba.
'''),
        code(PREAMBULO + '''
import math
import warnings

from evaluar_prueba import (FRACCION_MAS_RIESGOSA, UMBRAL_ALERTA, agregar_baselines, intervalo_bootstrap_por_dias,
                            metricas_de_negocio, metricas_por_mes)
from modelado import metricas
from aplicar_modelo import RUTA_PREDICCIONES

warnings.filterwarnings('ignore', category=DeprecationWarning)  # qcut de polars, sin efecto en los resultados
predicciones = agregar_baselines(pl.read_parquet(RUTA_PREDICCIONES))
datos_c = predicciones
datos_d = predicciones.filter(pl.col('objetivo_demorado').is_not_null())
print(f'C: {datos_c.height:,} vuelos de prueba · D: {datos_d.height:,} vuelos que salieron')
predicciones.select('FlightDate', 'Reporting_Airline', 'Origin', 'Dest', 'objetivo_cancelado', 'objetivo_demorado',
                    'p_cancelado', 'p_demora_si_sale', 'baseline_C', 'baseline_D').head(5)'''),
        md('''
## 1. Qué es cada columna

- `p_cancelado` = **modelo C**: promedio de TabPFN-4 y LightGBM (6 bloques).
- `p_demora_si_sale` = **modelo D**: TabPFN-4 (7 bloques).
- `baseline_C`, `baseline_D`: la tasa histórica 2022–2025 por aerolínea × origen × hora × mes (lo que "dice el itinerario").
- Combinados: P(demorado) = (1 − C) · D y P(a tiempo) = (1 − C) · (1 − D).

## 2. Modelo contra baseline, con intervalo de confianza

El IC95 de la diferencia de log-loss **remuestrea días** (bootstrap, 300 repeticiones): los vuelos de un mismo día comparten clima y congestión, así que no son independientes.
'''),
        code('''
MODELOS = {
    'D': {'datos': datos_d, 'y': 'objetivo_demorado', 'p': 'p_demora_si_sale', 'baseline': 'baseline_D'},
    'C': {'datos': datos_c, 'y': 'objetivo_cancelado', 'p': 'p_cancelado', 'baseline': 'baseline_C'},
}


def comparar_con_baseline(letra: str) -> dict:
    config = MODELOS[letra]
    y = config['datos'][config['y']].to_numpy()
    modelo = metricas(y, config['datos'][config['p']].to_numpy())
    baseline = metricas(y, config['datos'][config['baseline']].to_numpy())
    diferencia, inferior, superior = intervalo_bootstrap_por_dias(config['datos'], config['y'], config['p'], config['baseline'])
    return {
        'modelo': letra,
        'tasa': round(float(y.mean()), 4),
        'log_loss_baseline': round(baseline['log_loss'], 4),
        'log_loss_modelo': round(modelo['log_loss'], 4),
        'mejora_pct': round(100 * (baseline['log_loss'] - modelo['log_loss']) / baseline['log_loss'], 1),
        'ic95_diferencia': f'[{inferior:.4f}; {superior:.4f}]',
        'pr_auc_baseline': round(baseline['pr_auc'], 3),
        'pr_auc_modelo': round(modelo['pr_auc'], 3),
        'roc_auc_modelo': round(modelo['roc_auc'], 3),
        'brier_modelo': round(modelo['brier'], 4),
    }


comparacion = pl.DataFrame([comparar_con_baseline(letra) for letra in MODELOS])
comparacion
'''),
        md('''
**Lectura:** en demoras el log-loss baja de 0,492 a 0,362 (**−26,5%**); en cancelaciones, de 0,066 a 0,036 (**−45,6%**). Ninguno de los dos intervalos toca el cero: la mejora no es casualidad de unos pocos días. El PR-AUC se duplica en D (0,34 → 0,69) y se multiplica por 22 en C (0,024 → 0,53).

## 3. Pseudo-R² y accuracy con su piso trivial

Pseudo-R² de McFadden = 1 − log-loss / log-loss de predecir siempre la tasa observada. El accuracy (umbral 0,5) se muestra junto a su **piso trivial**: el accuracy de predecir siempre la clase mayoritaria.
'''),
        code('''
def entropia(tasa: float) -> float:
    return -(tasa * math.log(tasa) + (1 - tasa) * math.log(1 - tasa))


def pseudo_r2_y_accuracy(letra: str) -> dict:
    config = MODELOS[letra]
    y = config['datos'][config['y']].to_numpy()
    constante = entropia(float(y.mean()))
    modelo = metricas(y, config['datos'][config['p']].to_numpy())['log_loss']
    baseline = metricas(y, config['datos'][config['baseline']].to_numpy())['log_loss']
    negocio = metricas_de_negocio(y, config['datos'][config['p']].to_numpy())
    return {
        'modelo': letra,
        'pseudo_r2_baseline': round(1 - baseline / constante, 3),
        'pseudo_r2_modelo': round(1 - modelo / constante, 3),
        'accuracy_modelo': round(100 * negocio['accuracy'], 1),
        'accuracy_piso_trivial': round(100 * negocio['accuracy_trivial'], 1),
        'balanced_accuracy': round(100 * negocio['balanced_accuracy'], 1),
    }


pl.DataFrame([pseudo_r2_y_accuracy(letra) for letra in MODELOS])
'''),
        md('''
**Lectura:** el modelo explica el 30% de la incertidumbre en demoras y el 47% en cancelaciones; el itinerario, apenas el 5% y el 2%. En cambio, el accuracy de C (99,0%) casi no se distingue del de "nunca se cancela" (98,7%): por eso el proyecto se mide con log-loss, PR-AUC y pseudo-R².

## 4. Métricas de negocio (reglas fijadas antes de mirar la prueba)

- **Alerta** si la probabilidad es ≥ 0,5: ¿qué parte de las alertas se cumple (precisión) y qué parte de los casos anticipa (cobertura)?
- **10% más riesgoso**: si el centro de operaciones solo mira el 10% de vuelos con mayor probabilidad, ¿qué parte de los casos encuentra?
'''),
        code('''
def resumen_de_negocio(letra: str) -> dict:
    config = MODELOS[letra]
    y = config['datos'][config['y']].to_numpy()
    negocio = metricas_de_negocio(y, config['datos'][config['p']].to_numpy())
    return {
        'modelo': letra,
        'pct_vuelos_alertados': round(100 * negocio['alertas_pct_vuelos'], 1),
        'precision_alertas_pct': round(100 * negocio['precision_alertas'], 1),
        'cobertura_alertas_pct': round(100 * negocio['cobertura_alertas'], 1),
        'casos_en_10pct_mas_riesgoso_pct': round(100 * negocio['cobertura_decil_mas_riesgoso'], 1),
        'tasa_en_10pct_mas_riesgoso_pct': round(100 * negocio['tasa_en_decil_mas_riesgoso'], 1),
        'tasa_general_pct': round(100 * float(y.mean()), 1),
    }


print(f'Umbral de alerta: {UMBRAL_ALERTA} · fracción más riesgosa: {FRACCION_MAS_RIESGOSA:.0%}')
pl.DataFrame([resumen_de_negocio(letra) for letra in MODELOS])
'''),
        md('''
**Lectura:**
- **Demoras:** se alerta el 13% de los vuelos; **de cada 10 alertas, casi 8 se cumplen** (77%) y se anticipa casi la mitad de las demoras (47%). El 10% más riesgoso tiene una tasa de demora de 84%, contra 21% en general.
- **Cancelaciones:** con umbral 0,5 se alerta muy poco (0,5% de los vuelos) pero con 81% de precisión. Lo más útil es el ranking: **el 10% más riesgoso concentra el 83% de las cancelaciones**.

## 5. Calibración: ¿cuando dice 20%, pasa el 20%?
'''),
        code("Image(DIR_FIGURAS / '11_prueba_pr_y_calibracion.png', width=950)"),
        code('''
def calibracion_por_deciles(letra: str) -> pl.DataFrame:
    config = MODELOS[letra]
    etiquetas = [str(i) for i in range(1, 11)]
    con_decil = config['datos'].with_columns(pl.col(config['p']).qcut(10, labels=etiquetas, allow_duplicates=True).alias('decil'))
    return (con_decil.group_by('decil')
            .agg((100 * pl.col(config['p']).mean()).round(2).alias('predicha_pct'),
                 (100 * pl.col(config['y']).mean()).round(2).alias('observada_pct'), pl.len().alias('vuelos'))
            .with_columns(pl.col('decil').cast(pl.String).cast(pl.Int32)).sort('decil'))


for letra, config in MODELOS.items():
    predicha = 100 * config['datos'][config['p']].mean()
    observada = 100 * config['datos'][config['y']].mean()
    print(f'Modelo {letra}: predicha media {predicha:.2f}% · observada {observada:.2f}%')
    display(calibracion_por_deciles(letra).tail(3))
'''),
        md('''
**Lectura:**
- **D está muy bien calibrado**: predice en promedio 21,9% y pasa 21,5%; los deciles caen sobre la diagonal.
- **C subestima**: predice 1,05% y pasa 1,27%; en el decil más riesgoso, 8,6% predicho contra 10,4% real. La causa es un cambio de nivel: 2026 tuvo más cancelaciones (1,27%) que 2023–2025 (0,7–0,8%), y el modelo se entrenó con ese pasado. El **ranking** sigue siendo muy bueno (PR-AUC 0,53, ROC-AUC 0,94), pero las probabilidades absolutas quedan cortas.
- **No se recalibra con la prueba**: ajustar la calibración mirando estos datos sería leakage. Queda como limitación y como mejora (recalibrar periódicamente con los meses más recientes).

## 6. Estabilidad: mes por mes
'''),
        code('''
por_mes = []
for letra, config in MODELOS.items():
    tabla = metricas_por_mes(config['datos'], config['y'], config['p'], config['baseline'])
    por_mes.append(tabla.with_columns(pl.lit(letra).alias('modelo')))
(pl.concat(por_mes)
 .select('modelo', 'mes', 'vuelos', (100 * pl.col('tasa')).round(2).alias('tasa_pct'),
         pl.col('log_loss_baseline').round(4), pl.col('log_loss_modelo').round(4), pl.col('mejora_pct').round(1)))
'''),
        code("Image(DIR_FIGURAS / '14_prueba_por_mes.png', width=950)"),
        md('''
**Lectura:** en demoras la mejora es estable (25–28% todos los meses). En cancelaciones es máxima en **enero (58%)**, el mes de la tormenta del 25 de enero, y baja a 27% en abril–mayo, cuando casi no hay cancelaciones (0,5%). El modelo rinde más justo cuando más se lo necesita.

## 7. Qué mira el modelo (SHAP)

TabPFN por API no admite SHAP de árboles: se explica con el **LightGBM de respaldo**, que usa exactamente las mismas features. Es un **proxy** de lo que mira el modelo final, no su explicación exacta. Cálculo en `src/evaluar_prueba.py` (muestra de 20 mil vuelos de la prueba).
'''),
        code("Image(DIR_FIGURAS / '12_shap.png', width=950)"),
        code('''
reporte = Path('..', 'reports', 'evaluacion_prueba.md').read_text(encoding='utf-8')
print(reporte[reporte.index('## SHAP'):])
'''),
        md('''
**Lectura:** en demoras domina el **avión que llega** (37% del peso: holgura restante, atraso conocido, estado del tramo previo); en cancelaciones, la **congestión** del aeropuerto (31%) y la programación. Es coherente con el EDA y con la ablación.

## 8. Referencia: los componentes por separado

Estos números **no se usaron para elegir** (la elección se hizo en validación); se muestran para entender el aporte de cada pieza.
'''),
        code('''
COMPONENTES = [
    ('C · combinación final (TabPFN + LightGBM)', datos_c, 'objetivo_cancelado', 'p_cancelado'),
    ('C · TabPFN solo', datos_c, 'objetivo_cancelado', 'p_C'),
    ('C · LightGBM solo', datos_c, 'objetivo_cancelado', 'p_C_lightgbm'),
    ('D · TabPFN (final)', datos_d, 'objetivo_demorado', 'p_demora_si_sale'),
    ('D · LightGBM solo', datos_d, 'objetivo_demorado', 'p_D_lightgbm'),
]
filas = []
for nombre, datos, columna_y, columna_p in COMPONENTES:
    valores = metricas(datos[columna_y].to_numpy(), datos[columna_p].to_numpy())
    filas.append({'componente': nombre, 'log_loss': round(valores['log_loss'], 4), 'pr_auc': round(valores['pr_auc'], 3)})
pl.DataFrame(filas)
'''),
        md('''
**Lectura:** en la prueba, TabPFN solo (0,0359) queda apenas por delante de la combinación elegida (0,0361) en C: la ventaja del promedio que se vio en validación (+0,42%, casi toda en 2024) no se repitió. Es la razón para fijar los criterios antes y no elegir mirando la prueba: la diferencia es de 0,5% y cualquiera de los dos es muy superior al baseline. En D, TabPFN mejora a LightGBM 0,3%.

## 9. El vuelo protagonista

Se eligió con una **regla fija, sin mirar la predicción ni el resultado** (`src/vuelo_protagonista.py`): al azar, con semilla fija, entre los vuelos del peor día de la prueba (25 de enero de 2026) que salen entre las 12 y las 18 h de los 5 aeropuertos más grandes (ATL, DFW, DEN, ORD, CLT).
'''),
        code('''
print(Path('..', 'reports', 'vuelo_protagonista.md').read_text(encoding='utf-8'))
(predicciones.filter((pl.col('Reporting_Airline') == 'UA') & (pl.col('Flight_Number_Reporting_Airline') == 1812)
                     & (pl.col('FlightDate') == pl.date(2026, 1, 25)))
 .select('Origin', 'Dest', 'objetivo_cancelado', 'objetivo_demorado', pl.col('p_cancelado').round(4),
         pl.col('p_demora_si_sale').round(3), pl.col('p_demorado').round(3), pl.col('p_a_tiempo').round(3)))
'''),
        md('''
**Lectura:** a las 11:35 su avión había aterrizado la noche anterior (sin tramo previo en riesgo), pero Denver tenía 59 vuelos pendientes: era el 25 de enero de 2026, el peor día de cancelaciones de toda la serie. El modelo dio casi cero de cancelación (0,1%) y **52% de demora → alerta**. Salió 19 minutos tarde: demorado.

## Conclusiones

1. **El modelo le gana claramente al itinerario en la prueba**, mirada una sola vez: −26,5% de log-loss en demoras y −45,6% en cancelaciones, con intervalos de confianza por días que no tocan el cero. El pseudo-R² pasa de 0,05 a 0,30 en D y de 0,02 a 0,47 en C.
2. **Sirve para decidir:** de cada 10 alertas de demora, casi 8 se cumplen; y mirando solo el 10% de vuelos más riesgoso, el centro de operaciones encuentra el 39% de las demoras y el 83% de las cancelaciones.
3. **Lo que más pesa es lo que pasa ese día:** el avión que llega en demoras y la congestión en cancelaciones (SHAP del LightGBM de respaldo, como proxy).
4. **Es estable mes a mes** y rinde más en los días malos (enero: −58% en cancelaciones).
5. **Limitaciones:** C subestima el nivel de cancelaciones de 2026 (no se recalibra con la prueba); el modelo no ve lo que pasa en las 2 horas ni el avión planificado (el BTS registra el que voló); se usa clima observado, no pronóstico.
6. **Mejoras:** recalibrar C con meses recientes, pronóstico TAF, datos de tripulación, horizontes variables y CatBoost como respaldo.
'''),
    ]


NOTEBOOKS = {
    '01': ('01_datos_y_features.ipynb', notebook_datos),
    '02': ('02_eda.ipynb', notebook_eda),
    '03': ('03_modelado.ipynb', notebook_modelado),
    '04': ('04_evaluacion_final.ipynb', notebook_evaluacion),
}


def main() -> None:
    """Sin argumentos genera las cuatro; con argumentos (por ejemplo `04`), solo esas."""
    pedidas = sys.argv[1:] or list(NOTEBOOKS)
    for clave in pedidas:
        nombre, construir = NOTEBOOKS[clave]
        guardar(nombre, construir())


if __name__ == '__main__':
    main()
