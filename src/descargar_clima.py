"""Descarga el METAR horario de IEM por estación (todo el período en un pedido) y lo consolida en un parquet."""
import io
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import polars as pl
import requests

from config import (
    DIR_BTS_PARQUET, DIR_CLIMA_CSV, PRIMER_DIA_FUERA_DEL_PERIODO, PRIMER_MES, RUTA_AEROPUERTOS,
    RUTA_AEROPUERTOS_PRINCIPALES, RUTA_CLIMA,
)

URL_ASOS = 'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py'
VARIABLES_METAR = [
    'tmpf', 'dwpf', 'sknt', 'drct', 'gust', 'vsby',
    'skyc1', 'skyl1', 'skyc2', 'skyl2', 'skyc3', 'skyl3', 'wxcodes', 'p01i',
]
VARIABLES_NUMERICAS = ['tmpf', 'dwpf', 'sknt', 'drct', 'gust', 'vsby', 'skyl1', 'skyl2', 'skyl3']
PAUSA_ENTRE_PEDIDOS = 1  # segundos: IEM pide no saturar el servicio
# IEM responde 429 ("too many requests from your IP") con pedidos en paralelo (2026-12-13): uno por vez.
DESCARGAS_SIMULTANEAS = 1
# Destinos hasta cubrir el 95% de los vuelos desde los 30 aeropuertos (150 destinos); el resto queda sin clima de destino.
COBERTURA_DESTINOS = 0.95
ESPERAS_ENTRE_REINTENTOS = [60, 120, 300, 600]
# La traza ("T") es precipitación por debajo de 0,01 pulgadas: se codifica como 0,0001.
VALOR_TRAZA = '0.0001'


def rango_del_periodo() -> tuple[date, date]:
    """Inicio y fin (exclusivo) del pedido; arranca un día antes para tener el METAR previo al primer vuelo."""
    primer_dia = date(PRIMER_MES[0], PRIMER_MES[1], 1)
    return date.fromordinal(primer_dia.toordinal() - 1), PRIMER_DIA_FUERA_DEL_PERIODO


def parametros_del_pedido(estacion: str) -> list[tuple[str, str]]:
    inicio, fin = rango_del_periodo()
    parametros = [('station', estacion)]
    for variable in VARIABLES_METAR:
        parametros.append(('data', variable))
    parametros += [
        ('year1', str(inicio.year)), ('month1', str(inicio.month)), ('day1', str(inicio.day)),
        ('year2', str(fin.year)), ('month2', str(fin.month)), ('day2', str(fin.day)),
        ('tz', 'Etc/UTC'), ('format', 'onlycomma'), ('latlon', 'no'),
        ('missing', 'M'), ('trace', 'T'), ('direct', 'no'),
        # 3 = METAR de rutina, 4 = SPECI (reportes especiales cuando el tiempo cambia rápido).
        ('report_type', '3'), ('report_type', '4'),
    ]
    return parametros


def descargar_estacion(estacion: str, sesion: requests.Session) -> Path:
    destino = DIR_CLIMA_CSV / f'{estacion}.csv'
    if destino.exists():
        return destino
    respuesta = sesion.get(URL_ASOS, params=parametros_del_pedido(estacion), timeout=600)
    respuesta.raise_for_status()
    if not respuesta.text.startswith('station,valid'):
        raise ValueError(f'IEM devolvió algo inesperado para {estacion}: {respuesta.text[:200]}')
    temporal = destino.with_suffix('.csv.part')
    temporal.write_text(respuesta.text)
    temporal.rename(destino)
    return destino


def descargar_con_reintentos(estacion: str, sesion: requests.Session) -> None:
    for espera in ESPERAS_ENTRE_REINTENTOS:
        try:
            descargar_estacion(estacion, sesion)
            return
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as error:
            print(f'{estacion}: falló ({type(error).__name__}); espero {espera} s', flush=True)
            time.sleep(espera)
    print(f'{estacion}: FALLÓ, se agotaron los reintentos', flush=True)


def parsear_metar(texto_csv: str) -> pl.DataFrame:
    crudo = pl.read_csv(io.StringIO(texto_csv), infer_schema=False, null_values=['M'])
    precipitacion = pl.when(pl.col('p01i') == 'T').then(pl.lit(VALOR_TRAZA)).otherwise(pl.col('p01i'))
    metar = crudo.select(
        pl.col('station').alias('estacion'),
        pl.col('valid').str.to_datetime('%Y-%m-%d %H:%M', time_zone='UTC').alias('momento_utc'),
        *[pl.col(variable).cast(pl.Float32) for variable in VARIABLES_NUMERICAS],
        precipitacion.cast(pl.Float32).alias('p01i'),
        'skyc1', 'skyc2', 'skyc3', 'wxcodes',
    )
    # Puede haber dos reportes en el mismo minuto (METAR y SPECI): queda el último.
    return metar.unique(subset=['estacion', 'momento_utc'], keep='last', maintain_order=True)


def estaciones_en_orden_de_prioridad() -> list[str]:
    """Primero los 30 aeropuertos de origen; después los destinos, de más a menos vuelos desde ellos."""
    aeropuertos = pl.read_parquet(RUTA_AEROPUERTOS).filter(pl.col('estacion_iem').is_not_null())
    principales = pl.read_csv(RUTA_AEROPUERTOS_PRINCIPALES)['Origin'].to_list()
    vuelos_por_destino = (
        pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
        .filter(pl.col('Origin').is_in(principales))
        .group_by(pl.col('Dest').alias('codigo_bts')).len().collect()
    )
    ordenadas = (
        aeropuertos.join(vuelos_por_destino, on='codigo_bts', how='left')
        .with_columns(pl.col('codigo_bts').is_in(principales).alias('es_principal'), pl.col('len').fill_null(0))
        .sort(['es_principal', 'len'], descending=[True, True])
        .with_columns((pl.col('len').cum_sum() / pl.col('len').sum()).alias('cobertura_acumulada'))
    )
    necesarias = ordenadas.filter(pl.col('es_principal') | (pl.col('cobertura_acumulada').shift(1, fill_value=0) < COBERTURA_DESTINOS))
    return necesarias['estacion_iem'].unique(maintain_order=True).to_list()


def descargar_en_paralelo(estaciones: list[str]) -> None:
    def tarea(estacion: str) -> str:
        with requests.Session() as sesion:
            descargar_con_reintentos(estacion, sesion)
        time.sleep(PAUSA_ENTRE_PEDIDOS)
        return estacion

    with ThreadPoolExecutor(max_workers=DESCARGAS_SIMULTANEAS) as ejecutor:
        for numero, estacion in enumerate(ejecutor.map(tarea, estaciones), start=1):
            print(f'{numero}/{len(estaciones)} {estacion}: listo', flush=True)


def consolidar_csv() -> pl.DataFrame:
    tablas = [parsear_metar(ruta.read_text()) for ruta in sorted(DIR_CLIMA_CSV.glob('*.csv'))]
    return pl.concat(tablas).sort(['estacion', 'momento_utc'])


def main() -> None:
    DIR_CLIMA_CSV.mkdir(parents=True, exist_ok=True)
    descargar_en_paralelo(estaciones_en_orden_de_prioridad())
    clima = consolidar_csv()
    clima.write_parquet(RUTA_CLIMA, compression='zstd')
    print(f'{clima.height:,} reportes de {clima["estacion"].n_unique()} estaciones')


if __name__ == '__main__':
    main()
