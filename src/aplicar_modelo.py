"""Aplica los modelos finales a la prueba (enero–mayo de 2026) y guarda las probabilidades de cada vuelo.

Uso: .venv/bin/python src/aplicar_modelo.py
"""
import json

import joblib
import polars as pl

from config import DATA_PROCESSED, RAIZ
from modelado import ANIO_PRUEBA, DIR_FEATURES, agregar_tasas, predecir

DIR_MODELOS = RAIZ / 'models'
RUTA_CONFIGURACION = DIR_MODELOS / 'config_final.json'
RUTA_PREDICCIONES = DATA_PROCESSED / 'predicciones_prueba.parquet'
COLUMNAS_IDENTIFICACION = [
    'id_vuelo', 'FlightDate', 'salida_prog_utc', 'Reporting_Airline', 'Flight_Number_Reporting_Airline',
    'Tail_Number', 'Origin', 'Dest', 'objetivo_cancelado', 'objetivo_demorado',
]
COLUMNA_DE = {'C': 'p_cancelado', 'D': 'p_demora_si_sale'}


def cargar_prueba() -> pl.DataFrame:
    """Todos los vuelos de la prueba (también los cancelados), menos las cadenas del avión inconsistentes."""
    return pl.read_parquet(DIR_FEATURES / f'features_{ANIO_PRUEBA}.parquet').filter(~pl.col('cadena_inconsistente'))


def probabilidad(nombre: str, prueba: pl.DataFrame):
    artefacto = joblib.load(DIR_MODELOS / f'modelo_{nombre}.joblib')
    con_tasas = agregar_tasas(prueba, artefacto['tablas_tasas'], artefacto['media_tasas'])
    return predecir(artefacto, con_tasas)


def main() -> None:
    configuracion = json.loads(RUTA_CONFIGURACION.read_text(encoding='utf-8'))
    prueba = cargar_prueba()
    predicciones = prueba.select(COLUMNAS_IDENTIFICACION)
    for nombre in configuracion['modelos']:
        predicciones = predicciones.with_columns(pl.Series(f'p_{nombre}', probabilidad(nombre, prueba)))
        print(f'{nombre}: listo', flush=True)

    # Combinación elegida en validación, antes de mirar la prueba: el modelo principal solo o promediado con LightGBM.
    for letra, combinacion in configuracion['combinacion'].items():
        principal = pl.col(f'p_{letra}')
        final = (principal + pl.col(f'p_{letra}_lightgbm')) / 2 if combinacion == 'promedio_con_lightgbm' else principal
        predicciones = predicciones.with_columns(final.alias(COLUMNA_DE[letra]))
    predicciones = predicciones.with_columns(
        # Modelos encadenados (spec §2): P(demorado) = (1 − P(cancela)) · P(demora | sale).
        ((1 - pl.col('p_cancelado')) * pl.col('p_demora_si_sale')).alias('p_demorado'),
        ((1 - pl.col('p_cancelado')) * (1 - pl.col('p_demora_si_sale'))).alias('p_a_tiempo'),
    )
    predicciones.write_parquet(RUTA_PREDICCIONES)
    print(f'{predicciones.height:,} vuelos de prueba → {RUTA_PREDICCIONES}')


if __name__ == '__main__':
    main()
