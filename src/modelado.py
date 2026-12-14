"""Piezas de modelado compartidas: carga con muestreo, bloques de features, tasas históricas, modelos y métricas."""
import os
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import polars as pl
from catboost import CatBoostClassifier
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from tabpfn_client import TabPFNClassifier, set_access_token

from config import DATA_PROCESSED

DIR_FEATURES = DATA_PROCESSED / 'features'
OBJETIVOS = {'C': 'objetivo_cancelado', 'D': 'objetivo_demorado'}
SEMILLA = 2026

# Walk-forward (spec §5.1): cada pliegue entrena con los años anteriores al de validación.
PLIEGUES = {2024: [2022, 2023], 2025: [2022, 2023, 2024]}
ANIOS_FINAL = [2022, 2023, 2024, 2025]
ANIO_PRUEBA = 2026

CATEGORICAS = ['Reporting_Airline', 'Origin', 'Dest', 'previo_estado', 'avion_modelo']
VARIABLES_CLIMA = [
    'tmpf', 'sknt', 'vsby', 'p01i', 'rafaga', 'techo_pies', 'tormenta', 'nieve', 'congelante', 'lluvia', 'niebla',
]
VARIABLES_CONGESTION = ['salidas_2h', 'demora_media_2h', 'pct_demora15_2h', 'programadas_2h', 'pendientes_2h']
VARIABLES_AVISOS = ['avisos_ground_stop_6h', 'avisos_gdp_6h', 'avisos_cancelacion_6h']

# Tasas históricas suavizadas (target encoding), calculadas solo con el entrenamiento de cada pliegue.
CLAVES_TASAS = {
    'tasa_aerolinea_origen_hora_mes': ['Reporting_Airline', 'Origin', 'hora_local', 'mes'],
    'tasa_ruta': ['ruta'],
    'tasa_aerolinea_origen': ['Reporting_Airline', 'Origin'],
}
# Suavizado bayesiano: un grupo con pocos vuelos se acerca a la tasa global.
PESO_PREVIO = 50
COLUMNA_BASELINE = 'tasa_aerolinea_origen_hora_mes'

# TabPFN-4 por API: el token lo guarda el usuario; el código nunca lo imprime ni lo escribe.
RUTA_TOKEN_TABPFN = Path.home() / '.tabpfn_token'
# Versión que resuelve el servidor (verificado con estimate_cost el 2026-12-13): v4 con 4 estimadores.
PARAMETROS_TABPFN = {'n_estimators': 4, 'random_state': 0}


def columnas_por_lado(variables: list[str], infijo: str = '') -> list[str]:
    columnas = []
    for lado in ('origen', 'destino'):
        for variable in variables:
            columnas.append(f'{lado}_{infijo}{variable}')
    return columnas


BLOQUES = {
    'historicas': list(CLAVES_TASAS),
    'programacion': [
        'Reporting_Airline', 'Origin', 'Dest', 'hora_local', 'minuto_del_dia', 'dia_semana', 'mes', 'dia_del_anio',
        'distancia', 'duracion_programada', 'programadas_misma_hora_origen', 'dias_al_feriado',
    ],
    'avion_que_llega': [
        'previo_estado', 'previo_atraso_conocido', 'previo_margen_programado', 'previo_holgura_restante',
        # Quedan afuera tramos_del_dia (cuenta tramos posteriores) y previo_conecta (las cadenas que no conectan
        # se excluyen del modelado: son cambios de avión registrados después de ocurridos).
        'tramo_del_dia',
    ],
    'congestion': columnas_por_lado(VARIABLES_CONGESTION) + ['aerolinea_salidas_3h', 'aerolinea_demora_media_3h', 'aerolinea_pct_demora15_3h'],
    'clima': columnas_por_lado(VARIABLES_CLIMA, 'clima_'),
    'avion_faa': ['avion_edad', 'asientos', 'avion_modelo'],
    'avisos_faa': columnas_por_lado(VARIABLES_AVISOS),
}
ORDEN_BLOQUES = list(BLOQUES)


def columnas_de(bloques: list[str]) -> list[str]:
    columnas = []
    for bloque in bloques:
        columnas.extend(BLOQUES[bloque])
    return columnas


def cargar(anios: list[int], objetivo: str, tamanio_muestra: int | None = None) -> pl.DataFrame:
    """Carga los años pedidos; con tamanio_muestra, una muestra aleatoria reproducible."""
    datos = pl.scan_parquet([DIR_FEATURES / f'features_{anio}.parquet' for anio in anios])
    # Cadena del avión inconsistente: el BTS refleja el avión que terminó volando, no el planificado (ver ESTADO).
    datos = datos.filter(pl.col(objetivo).is_not_null() & ~pl.col('cadena_inconsistente'))
    if tamanio_muestra is None:
        return datos.collect()
    total = datos.select(pl.len()).collect().item()
    fraccion = min(1.0, tamanio_muestra / total)
    # Muestreo por hash: reproducible y sin cargar todo en memoria.
    clave = pl.struct('id_vuelo', 'FlightDate').hash(SEMILLA) % 1_000_000
    return datos.filter(clave < int(fraccion * 1_000_000)).collect()


# Target encoding fuera de pliegue: cada fila de entrenamiento recibe tasas calculadas sin su pliegue.
PLIEGUES_TASAS = 5


def pliegue_de_tasas() -> pl.Expr:
    """Pliegue reproducible de cada vuelo (por hash), igual en la muestra y en los datos completos."""
    return pl.struct('id_vuelo', 'FlightDate').hash(SEMILLA + 1) % PLIEGUES_TASAS


def tablas_de_tasas(anios: list[int], objetivo: str, excluir_pliegue: int | None = None) -> tuple[dict[str, pl.DataFrame], float]:
    """Tasas por grupo con TODOS los vuelos de los años indicados (no la muestra); opcionalmente sin un pliegue."""
    datos = pl.scan_parquet([DIR_FEATURES / f'features_{anio}.parquet' for anio in anios])
    datos = datos.filter(pl.col(objetivo).is_not_null() & ~pl.col('cadena_inconsistente'))
    if excluir_pliegue is not None:
        datos = datos.filter(pliegue_de_tasas() != excluir_pliegue)
    media = datos.select(pl.col(objetivo).mean()).collect().item()
    tablas = {}
    for nombre, claves in CLAVES_TASAS.items():
        tablas[nombre] = datos.group_by(claves).agg(
            ((pl.col(objetivo).sum() + PESO_PREVIO * media) / (pl.len() + PESO_PREVIO)).alias(nombre)
        ).collect()
    return tablas, media


def agregar_tasas(datos: pl.DataFrame, tablas: dict[str, pl.DataFrame], media: float) -> pl.DataFrame:
    for nombre, tabla in tablas.items():
        datos = datos.join(tabla, on=CLAVES_TASAS[nombre], how='left').with_columns(pl.col(nombre).fill_null(media))
    return datos


def agregar_tasas_fuera_de_pliegue(entrenamiento: pl.DataFrame, anios: list[int], objetivo: str) -> pl.DataFrame:
    """Cada fila de entrenamiento recibe tasas calculadas sin su pliegue: no ve su propio target (auditoría
    Gemini) y, a diferencia de excluir el año entero, no mezcla años con niveles distintos (2022 vs 2023).
    La validación y la prueba reciben las tasas de todos los datos de entrenamiento."""
    con_pliegue = entrenamiento.with_columns(pliegue_de_tasas().alias('_pliegue'))
    partes = []
    for pliegue in range(PLIEGUES_TASAS):
        tablas, media = tablas_de_tasas(anios, objetivo, excluir_pliegue=pliegue)
        partes.append(agregar_tasas(con_pliegue.filter(pl.col('_pliegue') == pliegue), tablas, media))
    return pl.concat(partes).drop('_pliegue')


def a_pandas(datos: pl.DataFrame, columnas: list[str], categorias: dict[str, list] | None = None) -> pd.DataFrame:
    """Pasa a pandas con categóricas consistentes entre entrenamiento y validación."""
    # Booleanos con nulos llegan a pandas como object: se pasan a float (nulo = NaN) antes.
    tabla = datos.select(columnas).with_columns(pl.col(pl.Boolean).cast(pl.Float32)).to_pandas()
    for columna in [c for c in CATEGORICAS if c in tabla.columns]:
        valores = categorias[columna] if categorias else sorted(tabla[columna].dropna().unique())
        tabla[columna] = pd.Categorical(tabla[columna], categories=valores)
    return tabla


def categorias_de(tabla: pd.DataFrame) -> dict[str, list]:
    return {c: list(tabla[c].cat.categories) for c in tabla.columns if isinstance(tabla[c].dtype, pd.CategoricalDtype)}


def separar_para_parada_temprana(entrenamiento: pl.DataFrame, fraccion: float = 0.1) -> tuple[pl.DataFrame, pl.DataFrame]:
    """El último 10% del entrenamiento (por fecha) se usa para la parada temprana: la validación no se toca."""
    ordenado = entrenamiento.sort('salida_prog_utc')
    corte = int(ordenado.height * (1 - fraccion))
    return ordenado.head(corte), ordenado.tail(ordenado.height - corte)


def entrenar_lightgbm(entrenamiento: pl.DataFrame, columnas: list[str], objetivo: str, parametros: dict | None = None):
    ajuste, parada = separar_para_parada_temprana(entrenamiento)
    x_ajuste = a_pandas(ajuste, columnas)
    categorias = categorias_de(x_ajuste)
    x_parada = a_pandas(parada, columnas, categorias)
    configuracion = {
        'objective': 'binary', 'learning_rate': 0.05, 'num_leaves': 127, 'min_child_samples': 200,
        'colsample_bytree': 0.8, 'subsample': 0.8, 'subsample_freq': 1, 'reg_lambda': 1.0,
        'n_estimators': 3000, 'verbose': -1, 'random_state': SEMILLA,
    }
    configuracion.update(parametros or {})
    modelo = lgb.LGBMClassifier(**configuracion)
    modelo.fit(
        x_ajuste, ajuste[objetivo].to_numpy(),
        eval_set=[(x_parada, parada[objetivo].to_numpy())],
        callbacks=[lgb.early_stopping(100, verbose=False)],
    )
    return modelo, categorias


def predecir_lightgbm(modelo, categorias: dict, datos: pl.DataFrame, columnas: list[str]) -> np.ndarray:
    return modelo.predict_proba(a_pandas(datos, columnas, categorias))[:, 1]


def preparar_catboost(datos: pl.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """CatBoost recibe las categóricas como texto."""
    tabla = a_pandas(datos, columnas)
    for columna in [c for c in columnas if c in CATEGORICAS]:
        tabla[columna] = tabla[columna].astype(str)
    return tabla


def entrenar_catboost(entrenamiento: pl.DataFrame, columnas: list[str], objetivo: str):
    ajuste, parada = separar_para_parada_temprana(entrenamiento)
    modelo = CatBoostClassifier(
        iterations=3000, learning_rate=0.08, depth=8, loss_function='Logloss', random_seed=SEMILLA,
        od_type='Iter', od_wait=100, verbose=False, thread_count=-1,
    )
    modelo.fit(
        preparar_catboost(ajuste, columnas), ajuste[objetivo].to_numpy(),
        cat_features=[c for c in columnas if c in CATEGORICAS],
        eval_set=(preparar_catboost(parada, columnas), parada[objetivo].to_numpy()),
    )
    return modelo


def entrenar_logistica(entrenamiento: pl.DataFrame, columnas: list[str], objetivo: str):
    tabla = a_pandas(entrenamiento, columnas)
    categoricas = [c for c in columnas if c in CATEGORICAS]
    numericas = [c for c in columnas if c not in CATEGORICAS]
    preprocesamiento = ColumnTransformer([
        ('numericas', make_pipeline(SimpleImputer(strategy='median', add_indicator=True), StandardScaler()), numericas),
        ('categoricas', OneHotEncoder(handle_unknown='infrequent_if_exist', min_frequency=500), categoricas),
    ])
    for columna in categoricas:
        tabla[columna] = tabla[columna].astype(str)
    modelo = make_pipeline(preprocesamiento, LogisticRegression(C=1.0, max_iter=300))
    modelo.fit(tabla, entrenamiento[objetivo].to_numpy())
    return modelo


def predecir_logistica(modelo, datos: pl.DataFrame, columnas: list[str]) -> np.ndarray:
    tabla = a_pandas(datos, columnas)
    for columna in [c for c in columnas if c in CATEGORICAS]:
        tabla[columna] = tabla[columna].astype(str)
    return modelo.predict_proba(tabla)[:, 1]


def metricas(y: np.ndarray, probabilidades: np.ndarray) -> dict[str, float]:
    recortadas = np.clip(probabilidades, 1e-6, 1 - 1e-6)
    return {
        'log_loss': log_loss(y, recortadas),
        'pr_auc': average_precision_score(y, recortadas),
        'roc_auc': roc_auc_score(y, recortadas),
        'brier': brier_score_loss(y, recortadas),
    }


class Cronometro:
    def __enter__(self):
        self.inicio = time.time()
        return self

    def __exit__(self, *args):
        self.segundos = time.time() - self.inicio


def entrenar(algoritmo: str, entrenamiento: pl.DataFrame, columnas: list[str], objetivo: str, parametros: dict | None = None) -> dict:
    """Entrena con el algoritmo pedido y devuelve un artefacto que `predecir` sabe usar."""
    if algoritmo == 'lightgbm':
        modelo, categorias = entrenar_lightgbm(entrenamiento, columnas, objetivo, parametros)
        return {'algoritmo': algoritmo, 'modelo': modelo, 'categorias': categorias, 'columnas': columnas}
    if algoritmo == 'catboost':
        return {'algoritmo': algoritmo, 'modelo': entrenar_catboost(entrenamiento, columnas, objetivo), 'columnas': columnas}
    if algoritmo == 'logistica':
        return {'algoritmo': algoritmo, 'modelo': entrenar_logistica(entrenamiento, columnas, objetivo), 'columnas': columnas}
    if algoritmo == 'tabpfn':
        return entrenar_tabpfn(entrenamiento, columnas, objetivo)
    raise ValueError(f'Algoritmo desconocido: {algoritmo}. Se esperaba lightgbm, catboost, logistica o tabpfn')


def predecir(artefacto: dict, datos: pl.DataFrame) -> np.ndarray:
    columnas = artefacto['columnas']
    if artefacto['algoritmo'] == 'lightgbm':
        return predecir_lightgbm(artefacto['modelo'], artefacto['categorias'], datos, columnas)
    if artefacto['algoritmo'] == 'catboost':
        return artefacto['modelo'].predict_proba(preparar_catboost(datos, columnas))[:, 1]
    if artefacto['algoritmo'] == 'tabpfn':
        return predecir_tabpfn(artefacto, datos)
    return predecir_logistica(artefacto['modelo'], datos, columnas)


def configurar_token_tabpfn() -> None:
    if os.environ.get('TABPFN_TOKEN'):
        return
    if not RUTA_TOKEN_TABPFN.exists():
        raise RuntimeError(f'Falta el token de TabPFN: definí TABPFN_TOKEN o guardalo en {RUTA_TOKEN_TABPFN}')
    set_access_token(RUTA_TOKEN_TABPFN.read_text(encoding='utf-8').strip())


def matriz_numerica(datos: pl.DataFrame, columnas: list[str], categorias: dict | None) -> pd.DataFrame:
    """TabPFN recibe números: las categóricas van como códigos enteros (faltante = NaN)."""
    tabla = a_pandas(datos, columnas, categorias)
    for columna in [c for c in columnas if c in CATEGORICAS]:
        codigos = tabla[columna].cat.codes.astype('float32')
        tabla[columna] = codigos.where(codigos >= 0, np.nan)
    return tabla.astype('float32')


def entrenar_tabpfn(contexto: pl.DataFrame, columnas: list[str], objetivo: str) -> dict:
    """En la API "entrenar" es subir el contexto: el artefacto guarda el contexto y lo resube al predecir
    (las predicciones son deterministas: verificado con dos corridas idénticas)."""
    categorias = categorias_de(a_pandas(contexto, columnas))
    return {
        'algoritmo': 'tabpfn', 'columnas': columnas, 'categorias': categorias,
        'x_contexto': matriz_numerica(contexto, columnas, categorias),
        'y_contexto': contexto[objetivo].to_numpy(),
    }


def predecir_tabpfn(artefacto: dict, datos: pl.DataFrame) -> np.ndarray:
    configurar_token_tabpfn()
    columnas = artefacto['columnas']
    modelo = TabPFNClassifier(
        categorical_features_indices=[i for i, c in enumerate(columnas) if c in CATEGORICAS], **PARAMETROS_TABPFN,
    )
    modelo.fit(artefacto['x_contexto'], artefacto['y_contexto'])
    return modelo.predict_proba(matriz_numerica(datos, columnas, artefacto['categorias']))[:, 1]
