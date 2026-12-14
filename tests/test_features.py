"""Tests anti-leakage: cambiar eventos posteriores al corte no puede cambiar las features (spec §4.4)."""
from datetime import date, datetime, timezone

import polars as pl

from features import (
    derivar_clima, features_avion_que_llega, features_clima, features_congestion, local_a_utc, preparar_vuelos,
)

AEROPUERTOS = pl.DataFrame({
    'codigo_bts': ['ATL', 'ORD', 'DEN'],
    'estacion_iem': ['ATL', 'ORD', 'DEN'],
    'tzname': ['UTC', 'UTC', 'UTC'],  # UTC para que las cuentas del test se lean directo
})
COLUMNAS_NULAS_PERMITIDAS = ['ArrDelay', 'DepDelay']


def vuelo(cola, origen, destino, hhmm, duracion, demora_salida, demora_llegada, cancelado=0):
    return {
        'FlightDate': date(2024, 7, 10), 'Reporting_Airline': 'AA', 'Tail_Number': cola,
        'Origin': origen, 'Dest': destino, 'CRSDepTime': hhmm, 'CRSElapsedTime': float(duracion),
        'DepDelay': demora_salida, 'ArrDelay': demora_llegada, 'Cancelled': cancelado,
    }


def escenario(demora_salida_previo, demora_llegada_previo):
    """Avión N1: tramo previo ATL→ORD sale 10:00 (llega 12:00); tramo objetivo ORD→DEN sale 14:00 (corte 12:00)."""
    filas = [
        vuelo('N1', 'ATL', 'ORD', 1000, 120, demora_salida_previo, demora_llegada_previo),
        vuelo('N1', 'ORD', 'DEN', 1400, 150, 45.0, 40.0),
    ]
    return preparar_vuelos(pl.DataFrame(filas), AEROPUERTOS)


def features_del_objetivo(vuelos):
    features = features_avion_que_llega(vuelos)
    id_objetivo = vuelos.filter(pl.col('Origin') == 'ORD')['id_vuelo'][0]
    return features.filter(pl.col('id_vuelo') == id_objetivo).drop('id_vuelo').to_dicts()[0]


def test_hora_local_a_utc_respeta_horario_de_verano():
    vuelos = pl.DataFrame({'local': [datetime(2024, 7, 10, 10, 0)], 'zona': ['America/Chicago']})

    convertido = local_a_utc(vuelos, 'local', 'zona', 'utc')

    assert convertido['utc'][0] == datetime(2024, 7, 10, 15, 0, tzinfo=timezone.utc)


def test_2400_es_medianoche_del_dia_siguiente():
    vuelos = preparar_vuelos(pl.DataFrame([vuelo('N9', 'ATL', 'ORD', 2400, 60, 0.0, 0.0)]), AEROPUERTOS)

    assert vuelos['salida_prog_utc'][0] == datetime(2024, 7, 11, 0, 0, tzinfo=timezone.utc)


def test_previo_en_vuelo_usa_su_demora_de_salida():
    # Sale 10:30 (antes del corte) y llega 12:25 (después del corte).
    features = features_del_objetivo(escenario(30.0, 25.0))

    assert features['previo_estado'] == 'en_vuelo'
    assert features['previo_atraso_conocido'] == 30.0
    assert features['previo_margen_programado'] == 120.0  # llega 12:00, sale 14:00


def test_previo_que_aterrizo_usa_su_demora_de_llegada():
    features = features_del_objetivo(escenario(-5.0, -10.0))

    assert features['previo_estado'] == 'aterrizo'
    assert features['previo_atraso_conocido'] == -10.0


def test_demora_de_llegada_posterior_al_corte_no_cambia_nada():
    base = features_del_objetivo(escenario(30.0, 25.0))
    perturbado = features_del_objetivo(escenario(30.0, 300.0))

    assert base == perturbado


def test_previo_sin_salir_solo_revela_la_cota_conocida():
    # Programado 10:00; en el corte (12:00) todavía no salió: se sabe que lleva al menos 120 minutos.
    con_150 = features_del_objetivo(escenario(150.0, 150.0))
    con_400 = features_del_objetivo(escenario(400.0, 400.0))

    assert con_150['previo_estado'] == 'demorado_en_tierra'
    assert con_150['previo_atraso_conocido'] == 120.0
    assert con_150 == con_400


def test_previo_cancelado_no_revela_la_cancelacion():
    cancelado = preparar_vuelos(pl.DataFrame([
        vuelo('N1', 'ATL', 'ORD', 1000, 120, None, None, cancelado=1),
        vuelo('N1', 'ORD', 'DEN', 1400, 150, 45.0, 40.0),
    ]), AEROPUERTOS)
    demorado = escenario(500.0, 500.0)

    assert features_del_objetivo(cancelado) == features_del_objetivo(demorado)


def congestion_en_ord(salidas_extra):
    """Objetivo ORD→DEN a las 14:00 (corte 12:00) más otras salidas de ORD."""
    filas = [vuelo('N1', 'ORD', 'DEN', 1400, 150, 0.0, 0.0)]
    for indice, (hhmm, demora) in enumerate(salidas_extra):
        filas.append(vuelo(f'X{indice}', 'ORD', 'ATL', hhmm, 120, demora, demora))
    vuelos = preparar_vuelos(pl.DataFrame(filas), AEROPUERTOS)
    objetivo = vuelos.filter(pl.col('Tail_Number') == 'N1')
    return features_congestion(vuelos, objetivo, 'Origin', 'origen_').drop('id_vuelo').to_dicts()[0]


def test_congestion_cuenta_solo_salidas_anteriores_al_corte():
    features = congestion_en_ord([(1030, 20.0), (1100, 40.0)])  # salen 10:50 y 11:40

    assert features['origen_salidas_2h'] == 2
    assert features['origen_demora_media_2h'] == 30.0
    assert features['origen_pct_demora15_2h'] == 1.0


def test_salida_posterior_al_corte_no_cambia_la_congestion():
    base = congestion_en_ord([(1030, 20.0)])
    # Programado 11:30 pero sale 13:00, después del corte: solo cuenta como pendiente.
    con_posterior = congestion_en_ord([(1030, 20.0), (1130, 90.0)])

    assert con_posterior['origen_salidas_2h'] == base['origen_salidas_2h']
    assert con_posterior['origen_demora_media_2h'] == base['origen_demora_media_2h']
    assert con_posterior['origen_pendientes_2h'] == base['origen_pendientes_2h'] + 1


def clima_en_el_corte(reportes):
    vuelos = preparar_vuelos(pl.DataFrame([vuelo('N1', 'ORD', 'DEN', 1400, 150, 0.0, 0.0)]), AEROPUERTOS)
    clima = pl.DataFrame({
        'estacion': ['ORD'] * len(reportes),
        'momento_utc': [datetime(2024, 7, 10, h, m, tzinfo=timezone.utc) for h, m, _ in reportes],
        'tmpf': [80.0] * len(reportes), 'sknt': [10.0] * len(reportes),
        'vsby': [v for _, _, v in reportes], 'p01i': [0.0] * len(reportes), 'gust': [None] * len(reportes),
        'skyc1': ['OVC'] * len(reportes), 'skyl1': [800.0] * len(reportes),
        'skyc2': [None] * len(reportes), 'skyl2': [None] * len(reportes),
        'skyc3': [None] * len(reportes), 'skyl3': [None] * len(reportes),
        'wxcodes': ['TSRA'] * len(reportes),
    }, schema_overrides={'skyc2': pl.Utf8, 'skyc3': pl.Utf8, 'skyl2': pl.Float64, 'skyl3': pl.Float64, 'gust': pl.Float64})
    return features_clima(vuelos, derivar_clima(clima), AEROPUERTOS, 'Origin', 'origen_').drop('id_vuelo').to_dicts()[0]


def test_clima_usa_el_ultimo_metar_antes_del_corte():
    features = clima_en_el_corte([(10, 51, 5.0), (11, 51, 2.0)])

    assert features['origen_vsby'] == 2.0
    assert features['origen_techo_pies'] == 800.0
    assert features['origen_tormenta'] is True


def test_metar_posterior_al_corte_no_cambia_el_clima():
    base = clima_en_el_corte([(11, 51, 2.0)])
    con_posterior = clima_en_el_corte([(11, 51, 2.0), (12, 51, 0.25)])

    assert base == con_posterior


def avisos_en_el_corte(envios):
    from features import clasificar_avisos, features_avisos_faa
    vuelos = preparar_vuelos(pl.DataFrame([vuelo('N1', 'ORD', 'DEN', 1400, 150, 0.0, 0.0)]), AEROPUERTOS)
    avisos = pl.DataFrame({
        'aeropuerto': ['ORD'] * len(envios),
        'titulo': [titulo for titulo, _, _ in envios],
        'envio_utc': [datetime(2024, 7, 10, h, m, tzinfo=timezone.utc) for _, h, m in envios],
    })
    return features_avisos_faa(vuelos, clasificar_avisos(avisos), 'Origin', 'origen_').drop('id_vuelo').to_dicts()[0]


def test_avisos_cuentan_solo_los_enviados_antes_del_corte():
    features = avisos_en_el_corte([
        ('CDM GROUND STOP', 9, 0), ('CDM GROUND DELAY PROGRAM', 11, 30), ('CDM GS CNX', 11, 45),
        ('CDM GROUND STOP', 12, 30),  # después del corte (12:00): no cuenta
    ])

    assert features == {
        'origen_avisos_ground_stop_6h': 1, 'origen_avisos_gdp_6h': 1, 'origen_avisos_cancelacion_6h': 1,
    }


def test_vuelo_que_salio_y_despues_se_cancelo_cuenta_como_salido():
    # Sale del gate 10:30 (antes del corte de las 12:00) y se cancela después: a las 12:00 se sabía que había salido.
    vuelos = preparar_vuelos(pl.DataFrame([
        vuelo('N1', 'ATL', 'ORD', 1000, 120, 30.0, None, cancelado=1),
        vuelo('N1', 'ORD', 'DEN', 1400, 150, 45.0, 40.0),
    ]), AEROPUERTOS)

    assert features_del_objetivo(vuelos)['previo_estado'] == 'en_vuelo'


def test_cadena_que_no_conecta_se_marca_inconsistente():
    vuelos = preparar_vuelos(pl.DataFrame([
        vuelo('N1', 'ATL', 'DEN', 1000, 120, 0.0, 0.0),  # termina en DEN, no en ORD
        vuelo('N1', 'ORD', 'DEN', 1400, 150, 0.0, 0.0),
    ]), AEROPUERTOS)

    assert features_del_objetivo(vuelos)['cadena_inconsistente'] is True
    assert features_del_objetivo(escenario(30.0, 25.0))['cadena_inconsistente'] is False
