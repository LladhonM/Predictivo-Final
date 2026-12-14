"""Tabla de aeropuertos del BTS con su estación meteorológica de IEM y su zona horaria."""
import time

import polars as pl
import requests

from config import DIR_BTS_PARQUET, RUTA_AEROPUERTOS

URL_RED_IEM = 'https://mesonet.agron.iastate.edu/geojson/network/{red}.geojson'
ESTADOS_Y_TERRITORIOS = [
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY',
    'LA', 'ME', 'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM', 'NY', 'NC', 'ND',
    'OH', 'OK', 'OR', 'PA', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY',
    'PR', 'VI', 'GU',
]
# En Puerto Rico e Islas Vírgenes el código OACI no se deriva del IATA (verificado en IEM el 2026-12-13).
EQUIVALENCIAS_MANUALES = {'SJU': 'TJSJ', 'BQN': 'TJBQ', 'PSE': 'TJPS', 'STT': 'TIST', 'STX': 'TISX'}
PAUSA_ENTRE_PEDIDOS = 1  # segundos

# Aeropuertos del BTS sin estación en IEM (2026-12-13), casi todos de Alaska y Hawái. Son solo destinos,
# pero la cadena del avión necesita su zona horaria para pasar sus salidas a UTC.
ZONAS_HORARIAS_MANUALES = {
    'AZA': 'America/Phoenix', 'BKG': 'America/Chicago', 'CLD': 'America/Los_Angeles',
    'FCA': 'America/Denver', 'GUF': 'America/Chicago', 'HHH': 'America/New_York',
    'MQT': 'America/Detroit', 'PBI': 'America/New_York', 'SCE': 'America/New_York',
    'USA': 'America/New_York', 'PPG': 'Pacific/Pago_Pago', 'SPN': 'Pacific/Saipan',
    'ITO': 'Pacific/Honolulu', 'KOA': 'Pacific/Honolulu', 'LIH': 'Pacific/Honolulu', 'OGG': 'Pacific/Honolulu',
    'BET': 'America/Anchorage', 'BRW': 'America/Anchorage', 'CDV': 'America/Anchorage',
    'DLG': 'America/Anchorage', 'FAI': 'America/Anchorage', 'GST': 'America/Juneau',
    'JNU': 'America/Juneau', 'KTN': 'America/Sitka', 'OME': 'America/Nome', 'OTZ': 'America/Nome',
    'PSG': 'America/Sitka', 'SCC': 'America/Anchorage', 'SIT': 'America/Sitka',
    'WRG': 'America/Sitka', 'YAK': 'America/Yakutat',
}


def estaciones_de_la_red(geojson: dict, red: str) -> list[dict]:
    estaciones = []
    for feature in geojson['features']:
        lon, lat = feature['geometry']['coordinates']
        estaciones.append({
            'estacion': feature['id'],
            'nombre': feature['properties'].get('sname'),
            'lat': lat,
            'lon': lon,
            'tzname': feature['properties'].get('tzname'),
            'red': red,
        })
    return estaciones


def descargar_estaciones_iem() -> pl.DataFrame:
    estaciones = []
    with requests.Session() as sesion:
        for estado in ESTADOS_Y_TERRITORIOS:
            red = f'{estado}_ASOS'
            respuesta = sesion.get(URL_RED_IEM.format(red=red), timeout=60)
            respuesta.raise_for_status()
            estaciones.extend(estaciones_de_la_red(respuesta.json(), red))
            time.sleep(PAUSA_ENTRE_PEDIDOS)
    return pl.DataFrame(estaciones)


def candidatos_de_estacion(codigo_bts: str) -> list[str]:
    """Ids posibles en IEM, en orden de preferencia: equivalencia manual, igual, con K, con P."""
    candidatos = [codigo_bts, f'K{codigo_bts}', f'P{codigo_bts}']
    if codigo_bts in EQUIVALENCIAS_MANUALES:
        candidatos.insert(0, EQUIVALENCIAS_MANUALES[codigo_bts])
    return candidatos


def buscar_estacion(codigo_bts: str, estaciones_por_id: dict[str, dict]) -> dict | None:
    for candidato in candidatos_de_estacion(codigo_bts):
        if candidato in estaciones_por_id:
            return estaciones_por_id[candidato]
    return None


def mapear_aeropuertos(codigos_bts: list[str], estaciones: pl.DataFrame) -> pl.DataFrame:
    estaciones_por_id = {fila['estacion']: fila for fila in estaciones.to_dicts()}
    filas = []
    for codigo in sorted(codigos_bts):
        estacion = buscar_estacion(codigo, estaciones_por_id) or {}
        filas.append({
            'codigo_bts': codigo,
            'estacion_iem': estacion.get('estacion'),
            'nombre': estacion.get('nombre'),
            'lat': estacion.get('lat'),
            'lon': estacion.get('lon'),
            'tzname': estacion.get('tzname') or ZONAS_HORARIAS_MANUALES.get(codigo),
        })
    esquema = {
        'codigo_bts': pl.Utf8, 'estacion_iem': pl.Utf8, 'nombre': pl.Utf8,
        'lat': pl.Float64, 'lon': pl.Float64, 'tzname': pl.Utf8,
    }
    return pl.DataFrame(filas, schema=esquema)


def codigos_bts_presentes() -> list[str]:
    vuelos = pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
    origenes = vuelos.select(pl.col('Origin').alias('codigo'))
    destinos = vuelos.select(pl.col('Dest').alias('codigo'))
    return pl.concat([origenes, destinos]).unique().collect()['codigo'].to_list()


def main() -> None:
    aeropuertos = mapear_aeropuertos(codigos_bts_presentes(), descargar_estaciones_iem())
    aeropuertos.write_parquet(RUTA_AEROPUERTOS)
    sin_estacion = aeropuertos.filter(pl.col('estacion_iem').is_null())['codigo_bts'].to_list()
    print(f'{aeropuertos.height} aeropuertos; sin estación IEM: {sin_estacion}')


if __name__ == '__main__':
    main()
