"""Descarga la lista diaria de avisos de Ground Stop y Ground Delay Program de la FAA (ATCSCC) y la consolida.

Fuente verificada el 2026-12-13: https://www.fly.faa.gov/adv/adv_list (un pedido por día). La lista trae
número, elemento de control (aeropuerto/centro), título breve y hora de envío (UTC, igual que el ADL TIME "Z").
"""
import re
import time
from datetime import date, datetime, timedelta, timezone

import polars as pl
import requests

from config import DATA_PROCESSED, DATA_RAW, PRIMER_DIA_FUERA_DEL_PERIODO, PRIMER_MES

URL_LISTA = 'https://www.fly.faa.gov/adv/adv_list'
DIR_AVISOS = DATA_RAW / 'avisos_faa'
RUTA_AVISOS = DATA_PROCESSED / 'avisos_faa.parquet'
PAUSA_ENTRE_PEDIDOS = 0.5  # segundos
ESPERAS_ENTRE_REINTENTOS = [5, 30, 120]
# Una fila de la tabla: número, elemento, fecha, título y hora de envío.
PATRON_FILA = re.compile(
    r'advn=\d+">(\d+)</a>\s*</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>',
    re.IGNORECASE,
)


def parametros_del_dia(dia: date) -> dict[str, str]:
    return {
        'whichAdvisories': 'ATCSCC', 'advisoryCategory': 'NotAll', 'date': dia.isoformat(),
        'gStop': 'true', 'gDelay': 'true',
        'airflow': 'false', 'ctop': 'false', 'route': 'false', 'other': 'false',
    }


def parsear_lista(html: str) -> list[dict]:
    avisos = []
    for numero, elemento, _, titulo, envio in PATRON_FILA.findall(html):
        envio_utc = datetime.strptime(envio.strip(), '%m/%d/%y %H:%M').replace(tzinfo=timezone.utc)
        avisos.append({
            'numero': int(numero),
            'elemento': elemento.strip(),
            'aeropuerto': elemento.strip().split('/')[0],
            'titulo': titulo.strip(),
            'envio_utc': envio_utc,
        })
    return avisos


def descargar_dia(dia: date, sesion: requests.Session) -> None:
    destino = DIR_AVISOS / f'{dia.isoformat()}.html'
    if destino.exists():
        return
    for espera in ESPERAS_ENTRE_REINTENTOS:
        try:
            respuesta = sesion.get(URL_LISTA, params=parametros_del_dia(dia), timeout=60)
            respuesta.raise_for_status()
            destino.write_text(respuesta.text, encoding='utf-8')
            return
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as error:
            print(f'{dia}: falló ({type(error).__name__}); espero {espera} s', flush=True)
            time.sleep(espera)
    print(f'{dia}: FALLÓ, se agotaron los reintentos', flush=True)


def consolidar() -> pl.DataFrame:
    avisos = []
    for ruta in sorted(DIR_AVISOS.glob('*.html')):
        avisos.extend(parsear_lista(ruta.read_text(encoding='utf-8')))
    esquema = {'numero': pl.Int32, 'elemento': pl.Utf8, 'aeropuerto': pl.Utf8, 'titulo': pl.Utf8,
               'envio_utc': pl.Datetime('us', 'UTC')}
    return pl.DataFrame(avisos, schema=esquema).unique().sort('envio_utc')


def main() -> None:
    DIR_AVISOS.mkdir(parents=True, exist_ok=True)
    dia = date(PRIMER_MES[0], PRIMER_MES[1], 1) - timedelta(days=1)
    with requests.Session() as sesion:
        while dia < PRIMER_DIA_FUERA_DEL_PERIODO:
            descargar_dia(dia, sesion)
            if dia.day == 1:
                print(f'{dia}: listo', flush=True)
            dia += timedelta(days=1)
            time.sleep(PAUSA_ENTRE_PEDIDOS)
    avisos = consolidar()
    avisos.write_parquet(RUTA_AVISOS)
    print(f'{avisos.height:,} avisos')
    print(avisos.group_by('titulo').len().sort('len', descending=True).head(15))


if __name__ == '__main__':
    main()
