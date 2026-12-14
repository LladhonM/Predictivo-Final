"""Construye la tabla de features de los vuelos que salen de los 30 aeropuertos principales, año por año.

Uso: .venv/bin/python src/construir_features.py [año ...]   (sin argumentos, todos los años)
"""
import sys
from datetime import date, timedelta

import polars as pl

from config import (
    ANIOS_SELECCION_AEROPUERTOS, DATA_PROCESSED, DIR_BTS_PARQUET, PRIMER_MES, RUTA_AEROPUERTOS,
    RUTA_AEROPUERTOS_PRINCIPALES, RUTA_AVIONES, ULTIMO_MES,
)
from descargar_avisos_faa import RUTA_AVISOS, consolidar as consolidar_avisos
from descargar_clima import consolidar_csv
from features import (
    clasificar_avisos, derivar_clima, features_aerolinea, features_avion_faa, features_avion_que_llega,
    features_avisos_faa, features_clima, features_congestion, features_programacion, preparar_vuelos,
)

DIR_FEATURES = DATA_PROCESSED / 'features'
# El tramo previo y las ventanas miran hasta 24 h hacia atrás: se cargan 2 días antes del año.
DIAS_DE_CONTEXTO = 2
CANTIDAD_MODELOS_FRECUENTES = 25
COLUMNAS_VUELOS = [
    'FlightDate', 'Reporting_Airline', 'Tail_Number', 'Flight_Number_Reporting_Airline', 'Origin', 'Dest',
    'CRSDepTime', 'CRSElapsedTime', 'DepDelay', 'ArrDelay', 'Cancelled', 'CancellationCode', 'Distance',
]


def cargar_vuelos_del_anio(anio: int) -> pl.DataFrame:
    inicio = date(anio, 1, 1) - timedelta(days=DIAS_DE_CONTEXTO)
    return (
        pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
        .filter(pl.col('FlightDate').is_between(inicio, date(anio, 12, 31)))
        .select(COLUMNAS_VUELOS)
        .collect()
    )


def modelos_frecuentes(aviones: pl.DataFrame, principales: list[str]) -> list[str]:
    """Los modelos con más aviones distintos volando desde los 30 aeropuertos en los años de entrenamiento."""
    colas = (
        pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
        .filter(pl.col('FlightDate').dt.year().is_in(ANIOS_SELECCION_AEROPUERTOS) & pl.col('Origin').is_in(principales))
        .select('Tail_Number').unique().collect()
    )
    por_modelo = (
        colas.join(aviones, left_on='Tail_Number', right_on='matricula', how='inner')
        .group_by('modelo').len().sort('len', descending=True)
    )
    return por_modelo.head(CANTIDAD_MODELOS_FRECUENTES)['modelo'].to_list()


def columnas_base(objetivo: pl.DataFrame) -> pl.DataFrame:
    """Identificación del vuelo, targets y columnas solo para EDA (no son features)."""
    return objetivo.select(
        'id_vuelo', 'FlightDate', 'salida_prog_utc', 'Reporting_Airline', 'Origin', 'Dest',
        (pl.col('Origin') + '-' + pl.col('Dest')).alias('ruta'),
        'Tail_Number', 'Flight_Number_Reporting_Airline',
        pl.col('Cancelled').cast(pl.Int8).alias('objetivo_cancelado'),
        pl.when(pl.col('Cancelled') == 0).then((pl.col('DepDelay') >= 15).cast(pl.Int8)).alias('objetivo_demorado'),
        pl.col('DepDelay').alias('eda_demora_salida_min'),
        pl.col('CancellationCode').alias('eda_codigo_cancelacion'),
    )


def construir_anio(anio: int, aeropuertos: pl.DataFrame, clima_derivado: pl.DataFrame, aviones: pl.DataFrame,
                   modelos: list[str], principales: list[str], avisos: pl.DataFrame) -> pl.DataFrame:
    vuelos = preparar_vuelos(cargar_vuelos_del_anio(anio), aeropuertos)
    # Sin matrícula se excluye: el BTS la deja vacía solo en cancelados (100% de cancelación en 2026),
    # así que su ausencia revela el resultado. Siguen como contexto (congestión) en `vuelos`.
    objetivo = vuelos.filter(
        pl.col('Origin').is_in(principales)
        & (pl.col('FlightDate').dt.year() == anio)
        & pl.col('Tail_Number').is_not_null()
    )

    bloques = [
        features_programacion(objetivo, vuelos),
        features_avion_que_llega(vuelos),
        features_congestion(vuelos, objetivo, 'Origin', 'origen_'),
        features_congestion(vuelos, objetivo, 'Dest', 'destino_'),
        features_aerolinea(vuelos, objetivo),
        features_clima(objetivo, clima_derivado, aeropuertos, 'Origin', 'origen_clima_'),
        features_clima(objetivo, clima_derivado, aeropuertos, 'Dest', 'destino_clima_'),
        features_avion_faa(objetivo, aviones, modelos),
        features_avisos_faa(objetivo, avisos, 'Origin', 'origen_'),
        features_avisos_faa(objetivo, avisos, 'Dest', 'destino_'),
    ]
    tabla = columnas_base(objetivo)
    for bloque in bloques:
        tabla = tabla.join(bloque, on='id_vuelo', how='left')
    return tabla


def main() -> None:
    anios = [int(argumento) for argumento in sys.argv[1:]] or list(range(PRIMER_MES[0], ULTIMO_MES[0] + 1))
    DIR_FEATURES.mkdir(parents=True, exist_ok=True)
    aeropuertos = pl.read_parquet(RUTA_AEROPUERTOS)
    principales = pl.read_csv(RUTA_AEROPUERTOS_PRINCIPALES)['Origin'].to_list()
    aviones = pl.read_parquet(RUTA_AVIONES)
    modelos = modelos_frecuentes(aviones, principales)
    clima_derivado = derivar_clima(consolidar_csv())
    # Si la descarga de avisos no terminó, se usan los días bajados hasta ahora (corrida preliminar).
    avisos_crudos = pl.read_parquet(RUTA_AVISOS) if RUTA_AVISOS.exists() else consolidar_avisos()
    avisos = clasificar_avisos(avisos_crudos)
    print(f'Avisos FAA: {avisos.height:,} (hasta {avisos_crudos["envio_utc"].max()})', flush=True)
    print(f'Clima: {clima_derivado["estacion"].n_unique()} estaciones', flush=True)

    for anio in anios:
        tabla = construir_anio(anio, aeropuertos, clima_derivado, aviones, modelos, principales, avisos)
        tabla.write_parquet(DIR_FEATURES / f'features_{anio}.parquet', compression='zstd')
        print(f'{anio}: {tabla.height:,} vuelos, {tabla.width} columnas', flush=True)


if __name__ == '__main__':
    main()
