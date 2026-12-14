"""Convierte un mes del BTS (parquet del espejo o zip oficial) a parquet con solo las columnas del proyecto."""
import io
import zipfile
from pathlib import Path

import polars as pl

from config import DIR_BTS_PARQUET
from utilidades import vacio_a_nulo

COLUMNAS_TEXTO = ['Reporting_Airline', 'Tail_Number', 'Origin', 'OriginState', 'Dest', 'DestState', 'CancellationCode']
# Horas locales en formato hhmm; pueden valer 2400.
COLUMNAS_HORA = ['CRSDepTime', 'DepTime', 'CRSArrTime', 'ArrTime']
COLUMNAS_DECIMALES = [
    'DepDelay', 'ArrDelay', 'CRSElapsedTime', 'Distance',
    # Causas de demora: solo para EDA, prohibidas como feature (spec §4.3).
    'CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay', 'LateAircraftDelay',
]
# Vienen como 0.00 / 1.00.
COLUMNAS_INDICADORAS = ['Cancelled', 'Diverted']

COLUMNAS_A_LEER = (
    ['FlightDate', 'Flight_Number_Reporting_Airline']
    + COLUMNAS_TEXTO + COLUMNAS_HORA + COLUMNAS_DECIMALES + COLUMNAS_INDICADORAS
)


def ruta_parquet_del_mes(anio: int, mes: int) -> Path:
    return DIR_BTS_PARQUET / f'bts_{anio}_{mes:02d}.parquet'


def leer_csv_del_zip(ruta_zip: Path) -> pl.DataFrame:
    """Lee el único CSV del zip oficial como texto, sin descomprimirlo a disco."""
    with zipfile.ZipFile(ruta_zip) as archivo:
        nombres_csv = [nombre for nombre in archivo.namelist() if nombre.endswith('.csv')]
        if len(nombres_csv) != 1:
            raise ValueError(f'Se esperaba un CSV en {ruta_zip.name} y hay {len(nombres_csv)}')
        contenido = archivo.read(nombres_csv[0])
    return pl.read_csv(io.BytesIO(contenido), columns=COLUMNAS_A_LEER, infer_schema=False)


def tipar_columnas(crudo: pl.DataFrame) -> pl.DataFrame:
    """Tipa las columnas partiendo de texto, sea cual sea el tipo de origen."""
    expresiones = [
        vacio_a_nulo('FlightDate').str.slice(0, 10).str.to_date('%Y-%m-%d'),
        vacio_a_nulo('Flight_Number_Reporting_Airline').cast(pl.Float64).cast(pl.Int32),
    ]
    for columna in COLUMNAS_TEXTO:
        expresiones.append(vacio_a_nulo(columna))
    for columna in COLUMNAS_HORA:
        expresiones.append(vacio_a_nulo(columna).cast(pl.Int16))
    for columna in COLUMNAS_DECIMALES:
        expresiones.append(vacio_a_nulo(columna).cast(pl.Float32))
    for columna in COLUMNAS_INDICADORAS:
        expresiones.append(vacio_a_nulo(columna).cast(pl.Float32).cast(pl.Int8))
    return crudo.select(expresiones)


def escribir_parquet(vuelos: pl.DataFrame, ruta_parquet: Path) -> int:
    # Se escribe a un temporal y se renombra: el parquet aparece completo o no aparece.
    temporal = ruta_parquet.with_suffix('.parquet.tmp')
    vuelos.write_parquet(temporal, compression='zstd')
    temporal.rename(ruta_parquet)
    return vuelos.height


def convertir_mes_a_parquet(ruta_zip: Path, ruta_parquet: Path) -> int:
    return escribir_parquet(tipar_columnas(leer_csv_del_zip(ruta_zip)), ruta_parquet)


def convertir_parquet_del_espejo(ruta_entrada: Path, ruta_parquet: Path) -> int:
    crudo = pl.read_parquet(ruta_entrada, columns=COLUMNAS_A_LEER)
    return escribir_parquet(tipar_columnas(crudo), ruta_parquet)
