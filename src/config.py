"""Rutas y constantes compartidas por todos los scripts del proyecto."""
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATA_RAW = RAIZ / 'data' / 'raw'
DATA_PROCESSED = RAIZ / 'data' / 'processed'
REPORTS = RAIZ / 'reports'

DIR_BTS_CRUDO = DATA_RAW / 'bts'
DIR_BTS_PARQUET = DATA_PROCESSED / 'bts'
DIR_CLIMA_CSV = DATA_RAW / 'clima'
ZIP_REGISTRO_FAA = DATA_RAW / 'faa_registro' / 'ReleasableAircraft.zip'

RUTA_AEROPUERTOS = DATA_PROCESSED / 'aeropuertos.parquet'
RUTA_CLIMA = DATA_PROCESSED / 'clima_metar.parquet'
RUTA_AVIONES = DATA_PROCESSED / 'aviones_faa.parquet'
RUTA_AEROPUERTOS_PRINCIPALES = DATA_PROCESSED / 'aeropuertos_principales.csv'

# Período: de enero de 2022 a mayo de 2026, el último mes del espejo de Hugging Face
# (el sitio del BTS estuvo caído el 2026-12-13 y el final es el 2026-12-14).
PRIMER_MES = (2022, 1)
ULTIMO_MES = (2026, 5)
PRIMER_DIA_FUERA_DEL_PERIODO = date(2026, 6, 1)

# Los 30 aeropuertos se eligen solo con años de entrenamiento (spec §3.2).
ANIOS_SELECCION_AEROPUERTOS = [2022, 2023, 2024]
CANTIDAD_AEROPUERTOS = 30
