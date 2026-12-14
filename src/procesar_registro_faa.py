"""Arma una tabla de aviones por matrícula con el registro de la FAA, sin datos de los dueños."""
import io
import zipfile
from pathlib import Path

import polars as pl

from config import RUTA_AVIONES, ZIP_REGISTRO_FAA
from utilidades import vacio_a_nulo

# Solo columnas del avión: el registro también trae nombre y dirección del dueño, que no se leen.
COLUMNAS_VIGENTES = {'N-NUMBER': 'n_number', 'MFR MDL CODE': 'codigo_modelo', 'YEAR MFR': 'anio_fabricacion'}
COLUMNAS_BAJAS = {
    'N-NUMBER': 'n_number',
    'MFR-MDL-CODE': 'codigo_modelo',
    'YEAR-MFR': 'anio_fabricacion',
    'CANCEL-DATE': 'fecha_baja',
}
COLUMNAS_MODELOS = {'CODE': 'codigo_modelo', 'MFR': 'fabricante', 'MODEL': 'modelo', 'NO-ENG': 'motores', 'NO-SEATS': 'asientos'}


def leer_tabla_del_zip(ruta_zip: Path, nombre_archivo: str, columnas: dict[str, str]) -> pl.DataFrame:
    with zipfile.ZipFile(ruta_zip) as archivo:
        # Los archivos empiezan con BOM; los caracteres raros solo aparecen en campos que no se usan.
        texto = archivo.read(nombre_archivo).decode('utf-8-sig', errors='replace')
    crudo = pl.read_csv(
        io.StringIO(texto),
        columns=list(columnas),
        infer_schema=False,
        truncate_ragged_lines=True,
        # Los archivos no usan comillas para delimitar, pero algunos modelos las traen adentro ("A"-SCOUT).
        quote_char=None,
    )
    return crudo.select([vacio_a_nulo(original).alias(nuevo) for original, nuevo in columnas.items()])


def combinar_vigentes_y_bajas(vigentes: pl.DataFrame, bajas: pl.DataFrame) -> pl.DataFrame:
    """Si la matrícula está vigente manda ese registro; si no, la baja más reciente."""
    bajas_recientes = (
        bajas.sort('fecha_baja', descending=True, nulls_last=True)
        .unique(subset='n_number', keep='first', maintain_order=True)
        .drop('fecha_baja')
    )
    bajas_sin_vigente = bajas_recientes.join(vigentes.select('n_number'), on='n_number', how='anti')
    return pl.concat([
        vigentes.with_columns(fuente=pl.lit('vigente')),
        bajas_sin_vigente.with_columns(fuente=pl.lit('baja')),
    ])


def construir_tabla_aviones(ruta_zip: Path) -> pl.DataFrame:
    vigentes = leer_tabla_del_zip(ruta_zip, 'MASTER.txt', COLUMNAS_VIGENTES)
    bajas = leer_tabla_del_zip(ruta_zip, 'DEREG.txt', COLUMNAS_BAJAS)
    modelos = leer_tabla_del_zip(ruta_zip, 'ACFTREF.txt', COLUMNAS_MODELOS)

    aviones = combinar_vigentes_y_bajas(vigentes, bajas).join(modelos, on='codigo_modelo', how='left')
    # strict=False: un año o un número de asientos no numérico queda nulo; se cuenta en el reporte.
    return aviones.select(
        (pl.lit('N') + pl.col('n_number')).alias('matricula'),
        pl.col('anio_fabricacion').cast(pl.Int16, strict=False),
        'fabricante',
        'modelo',
        pl.col('motores').cast(pl.Int16, strict=False),
        pl.col('asientos').cast(pl.Int16, strict=False),
        'fuente',
    )


def main() -> None:
    aviones = construir_tabla_aviones(ZIP_REGISTRO_FAA)
    RUTA_AVIONES.parent.mkdir(parents=True, exist_ok=True)
    aviones.write_parquet(RUTA_AVIONES)
    print(aviones.group_by('fuente').len())


if __name__ == '__main__':
    main()
