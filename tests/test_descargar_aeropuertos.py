import polars as pl

from descargar_aeropuertos import estaciones_de_la_red, mapear_aeropuertos

GEOJSON_DE_PRUEBA = {
    'features': [
        {'id': 'ORD', 'properties': {'sname': 'Chicago OHare', 'tzname': 'America/Chicago'},
         'geometry': {'type': 'Point', 'coordinates': [-87.9, 41.98]}},
        {'id': 'PANC', 'properties': {'sname': 'Anchorage', 'tzname': 'America/Anchorage'},
         'geometry': {'type': 'Point', 'coordinates': [-149.99, 61.17]}},
        {'id': 'TJSJ', 'properties': {'sname': 'San Juan', 'tzname': 'America/Puerto_Rico'},
         'geometry': {'type': 'Point', 'coordinates': [-66.0, 18.44]}},
    ]
}


def estaciones_de_prueba() -> pl.DataFrame:
    return pl.DataFrame(estaciones_de_la_red(GEOJSON_DE_PRUEBA, 'XX_ASOS'))


def test_lee_coordenadas_en_orden_lon_lat():
    chicago = estaciones_de_la_red(GEOJSON_DE_PRUEBA, 'IL_ASOS')[0]

    assert chicago['lat'] == 41.98
    assert chicago['lon'] == -87.9
    assert chicago['tzname'] == 'America/Chicago'


def test_mapea_codigo_igual_oaci_con_p_y_equivalencia_manual():
    aeropuertos = mapear_aeropuertos(['ORD', 'ANC', 'SJU'], estaciones_de_prueba())

    estacion_por_codigo = dict(zip(aeropuertos['codigo_bts'], aeropuertos['estacion_iem']))
    assert estacion_por_codigo == {'ANC': 'PANC', 'ORD': 'ORD', 'SJU': 'TJSJ'}


def test_sin_estacion_pero_con_zona_horaria_manual():
    aeropuertos = mapear_aeropuertos(['OGG'], estaciones_de_prueba())

    assert aeropuertos['estacion_iem'].to_list() == [None]
    assert aeropuertos['tzname'].to_list() == ['Pacific/Honolulu']


def test_codigo_sin_estacion_queda_nulo():
    aeropuertos = mapear_aeropuertos(['XYZ'], estaciones_de_prueba())

    assert aeropuertos['estacion_iem'].to_list() == [None]
    assert aeropuertos['tzname'].to_list() == [None]
