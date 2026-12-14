"""Elige los aeropuertos de origen con más salidas programadas en los años de entrenamiento."""
import polars as pl

from config import ANIOS_SELECCION_AEROPUERTOS, CANTIDAD_AEROPUERTOS, DIR_BTS_PARQUET, RUTA_AEROPUERTOS_PRINCIPALES


def seleccionar_aeropuertos_principales(vuelos: pl.LazyFrame, anios: list[int], cantidad: int) -> pl.DataFrame:
    # Cuentan los cancelados: son salidas programadas, y el modelo C también los predice.
    return (
        vuelos.filter(pl.col('FlightDate').dt.year().is_in(anios))
        .group_by('Origin')
        .agg(pl.len().alias('salidas_programadas'))
        .sort(['salidas_programadas', 'Origin'], descending=[True, False])
        .head(cantidad)
        .collect()
    )


def main() -> None:
    vuelos = pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
    principales = seleccionar_aeropuertos_principales(vuelos, ANIOS_SELECCION_AEROPUERTOS, CANTIDAD_AEROPUERTOS)
    principales.write_csv(RUTA_AEROPUERTOS_PRINCIPALES)
    print(principales['Origin'].to_list())


if __name__ == '__main__':
    main()
