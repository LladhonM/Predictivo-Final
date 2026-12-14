from datetime import date

import polars as pl

from seleccionar_aeropuertos import seleccionar_aeropuertos_principales


def test_cuenta_solo_los_anios_de_seleccion_e_incluye_cancelados():
    vuelos = pl.LazyFrame({
        'FlightDate': [date(2022, 1, 1), date(2022, 1, 1), date(2023, 5, 1), date(2025, 1, 1), date(2025, 1, 1), date(2025, 1, 1)],
        'Origin': ['ORD', 'ATL', 'ATL', 'DEN', 'DEN', 'DEN'],
        'Cancelled': [0, 1, 0, 0, 0, 0],
    })

    principales = seleccionar_aeropuertos_principales(vuelos, anios=[2022, 2023, 2024], cantidad=2)

    # DEN tiene más vuelos, pero solo en 2025, que no cuenta para la selección.
    assert principales['Origin'].to_list() == ['ATL', 'ORD']
    assert principales['salidas_programadas'].to_list() == [2, 1]
