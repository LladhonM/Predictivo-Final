"""Elige el vuelo protagonista de la presentación con una regla fija y "a ciegas" (sin mirar predicción ni resultado),
y después muestra qué se sabía en el corte, qué predijo el modelo y qué pasó.

Regla: al azar (semilla fija) entre los vuelos del peor día de la prueba (2026-01-25) que salen por la tarde
(12 a 18 h local) de los 5 aeropuertos más grandes del recorte.
Uso: .venv/bin/python src/vuelo_protagonista.py
"""
from datetime import date

import polars as pl

from aplicar_modelo import RUTA_PREDICCIONES, cargar_prueba
from config import REPORTS

DIA = date(2026, 1, 25)
AEROPUERTOS = ['ATL', 'DFW', 'DEN', 'ORD', 'CLT']
SEMILLA = 2026
COLUMNAS_CORTE = [
    'previo_estado', 'previo_atraso_conocido', 'previo_margen_programado',
    'origen_pendientes_2h', 'origen_demora_media_2h', 'origen_clima_nieve', 'origen_clima_congelante',
    'origen_clima_vsby', 'origen_clima_tmpf', 'origen_avisos_ground_stop_6h', 'origen_avisos_gdp_6h',
    'destino_avisos_ground_stop_6h', 'destino_avisos_gdp_6h', 'destino_clima_nieve',
]


def elegir_vuelo() -> pl.DataFrame:
    candidatos = cargar_prueba().filter(
        (pl.col('FlightDate') == DIA) & pl.col('Origin').is_in(AEROPUERTOS) & pl.col('hora_local').is_between(12, 17)
    )
    # Orden estable antes de muestrear: la elección no depende del orden de lectura.
    return candidatos.sort('id_vuelo').sample(1, seed=SEMILLA)


def main() -> None:
    vuelo = elegir_vuelo()
    predicciones = pl.read_parquet(RUTA_PREDICCIONES)
    detalle = vuelo.join(
        predicciones.select('id_vuelo', 'p_cancelado', 'p_demora_si_sale', 'p_demorado', 'p_a_tiempo'), on='id_vuelo',
    )
    fila = detalle.to_dicts()[0]
    lineas = ['# Vuelo protagonista (regla fija, elegido sin mirar predicción ni resultado)', '',
              f"{fila['Reporting_Airline']}{fila['Flight_Number_Reporting_Airline']} {fila['Origin']} → {fila['Dest']}, "
              f"{fila['FlightDate']} {fila['hora_local']}:{fila['minuto_del_dia'] % 60:02d} local, matrícula {fila['Tail_Number']}", '',
              '## Lo que se sabía en el corte (2 h antes)']
    for columna in COLUMNAS_CORTE:
        lineas.append(f'- {columna}: {fila[columna]}')
    lineas += ['', '## Lo que predijo el modelo',
               f"- P(cancela) {fila['p_cancelado']:.1%} · P(demora | sale) {fila['p_demora_si_sale']:.1%} · "
               f"P(demorado) {fila['p_demorado']:.1%} · P(a tiempo) {fila['p_a_tiempo']:.1%}",
               '', '## Lo que pasó',
               f"- Cancelado: {fila['objetivo_cancelado']} · demora de salida: {fila['eda_demora_salida_min']} min"]
    (REPORTS / 'vuelo_protagonista.md').write_text('\n'.join(lineas) + '\n', encoding='utf-8')
    print('\n'.join(lineas))


if __name__ == '__main__':
    main()
