"""Baja los meses del BTS desde el espejo de Hugging Face (rwcitek/bts) y los convierte a parquet.

El sitio oficial (transtats.bts.gov) estuvo caído el 2026-12-13. El espejo publica los mismos
archivos mensuales del BTS en parquet, con las 108 columnas originales.
"""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from config import DIR_BTS_CRUDO, DIR_BTS_PARQUET, PRIMER_MES, ULTIMO_MES
from convertir_bts import convertir_parquet_del_espejo, ruta_parquet_del_mes

URL_ARBOL = 'https://huggingface.co/api/datasets/rwcitek/bts/tree/main?recursive=true'
URL_ARCHIVO = 'https://huggingface.co/datasets/rwcitek/bts/resolve/main/{ruta}'
# Solo la carpeta BTS/: la carpeta BTS.data.dict/ tiene el diccionario de datos con la misma estructura.
PATRON_MES = re.compile(r'^BTS/Year=(\d+)/Month=(\d+)/.+\.parquet$')
# Con 4 en paralelo algunas descargas se trabaron (2026-12-13): se baja a 2.
DESCARGAS_SIMULTANEAS = 2
TAMANIO_BLOQUE = 1024 * 1024  # bytes por escritura
ESPERAS_ENTRE_REINTENTOS = [5, 30, 120]  # segundos


def archivos_por_mes(arbol: list[dict]) -> dict[tuple[int, int], list[str]]:
    """Agrupa las rutas del espejo por (año, mes); un mes puede venir partido en varios archivos."""
    archivos = {}
    for entrada in arbol:
        coincidencia = PATRON_MES.search(entrada['path'])
        if entrada.get('type') != 'file' or coincidencia is None:
            continue
        anio_mes = (int(coincidencia.group(1)), int(coincidencia.group(2)))
        archivos.setdefault(anio_mes, []).append(entrada['path'])
    return archivos


def descargar(ruta_remota: str, destino: Path) -> None:
    temporal = destino.with_suffix('.part')
    # timeout=(conexión, lectura): si pasan 60 s sin recibir datos, se corta y se reintenta.
    with requests.get(URL_ARCHIVO.format(ruta=ruta_remota), stream=True, timeout=(30, 60)) as respuesta:
        respuesta.raise_for_status()
        with open(temporal, 'wb') as salida:
            for bloque in respuesta.iter_content(chunk_size=TAMANIO_BLOQUE):
                salida.write(bloque)
    temporal.rename(destino)


def descargar_con_reintentos(ruta_remota: str, destino: Path) -> bool:
    for intento, espera in enumerate(ESPERAS_ENTRE_REINTENTOS, start=1):
        try:
            descargar(ruta_remota, destino)
            return True
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError,
                requests.exceptions.ChunkedEncodingError) as error:
            print(f'{destino.name}: intento {intento} falló ({type(error).__name__}); espero {espera} s', flush=True)
            time.sleep(espera)
    return False


def procesar_mes(anio_mes: tuple[int, int], rutas_remotas: list[str]) -> str:
    anio, mes = anio_mes
    if ruta_parquet_del_mes(anio, mes).exists():
        return f'{anio}-{mes:02d}: ya estaba convertido'
    if len(rutas_remotas) != 1:
        return f'{anio}-{mes:02d}: REVISAR, el espejo tiene {len(rutas_remotas)} archivos para este mes'

    crudo = DIR_BTS_CRUDO / f'espejo_{anio}_{mes:02d}.parquet'
    if not crudo.exists() and not descargar_con_reintentos(rutas_remotas[0], crudo):
        return f'{anio}-{mes:02d}: FALLÓ, se agotaron los reintentos'
    filas = convertir_parquet_del_espejo(crudo, ruta_parquet_del_mes(anio, mes))
    crudo.unlink()
    return f'{anio}-{mes:02d}: {filas:,} vuelos'


def main() -> None:
    DIR_BTS_CRUDO.mkdir(parents=True, exist_ok=True)
    DIR_BTS_PARQUET.mkdir(parents=True, exist_ok=True)
    arbol = requests.get(URL_ARBOL, timeout=60).json()
    disponibles = archivos_por_mes(arbol)
    meses = [anio_mes for anio_mes in sorted(disponibles) if PRIMER_MES <= anio_mes <= ULTIMO_MES]

    with ThreadPoolExecutor(max_workers=DESCARGAS_SIMULTANEAS) as ejecutor:
        resultados = ejecutor.map(lambda anio_mes: procesar_mes(anio_mes, disponibles[anio_mes]), meses)
        for resultado in resultados:
            print(resultado, flush=True)


if __name__ == '__main__':
    main()
