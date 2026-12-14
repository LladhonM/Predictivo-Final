from datetime import date, datetime, timezone

import pytest

from descargar_clima import parsear_metar, rango_del_periodo

CSV_DE_PRUEBA = (
    'station,valid,tmpf,dwpf,sknt,drct,gust,vsby,skyc1,skyl1,skyc2,skyl2,skyc3,skyl3,wxcodes,p01i\n'
    'ORD,2026-09-01 00:51,81.00,60.00,5.00,180.00,M,10.00,FEW,5000.00,M,M,M,M,M,0.00\n'
    'ORD,2026-09-01 01:51,80.00,61.00,22.00,200.00,35.00,1.50,OVC,800.00,M,M,M,M,+TSRA,T\n'
    'ORD,2026-09-01 01:51,80.00,61.00,22.00,200.00,35.00,1.50,OVC,800.00,M,M,M,M,+TSRA,T\n'
)


def test_rango_arranca_un_dia_antes_y_termina_con_el_periodo():
    assert rango_del_periodo() == (date(2021, 12, 31), date(2026, 6, 1))


def test_parsea_faltantes_traza_y_hora_utc():
    metar = parsear_metar(CSV_DE_PRUEBA)

    assert metar.height == 2  # el duplicado se descarta
    assert metar['momento_utc'][0] == datetime(2026, 9, 1, 0, 51, tzinfo=timezone.utc)
    assert metar['gust'].to_list() == [None, 35.0]
    assert metar['p01i'].to_list()[1] == pytest.approx(0.0001)  # Float32 no representa 0,0001 exacto
    assert metar['wxcodes'].to_list() == [None, '+TSRA']
