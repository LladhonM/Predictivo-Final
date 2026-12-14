import zipfile

from procesar_registro_faa import construir_tabla_aviones

MASTER = (
    '﻿N-NUMBER,SERIAL NUMBER,MFR MDL CODE,ENG MFR MDL,YEAR MFR,NAME,\r\n'
    '100  ,5334      ,1384013,17003,2015,DUENIO UNO      ,\r\n'
    '200AA,9         ,1384013,17003,    ,DUENIO DOS      ,\r\n'
)
DEREG = (
    '﻿N-NUMBER,SERIAL-NUMBER,MFR-MDL-CODE,STATUS-CODE,NAME,YEAR-MFR,CANCEL-DATE,\r\n'
    '100  ,1111      ,9999999,V ,VIEJO DUENIO     ,1990,20100101,\r\n'
    '300BB,2222      ,1384013,V ,OTRO             ,2008,20230105,\r\n'
    '300BB,2222      ,1384013,V ,OTRO             ,2001,20180301,\r\n'
)
ACFTREF = (
    '﻿CODE,MFR,MODEL,TYPE-ACFT,NO-ENG,NO-SEATS,\r\n'
    '1384013,BOEING                        ,737-8               ,5,02,189,\r\n'
)


def crear_zip_faa(carpeta):
    ruta_zip = carpeta / 'ReleasableAircraft.zip'
    with zipfile.ZipFile(ruta_zip, 'w') as archivo:
        archivo.writestr('MASTER.txt', MASTER)
        archivo.writestr('DEREG.txt', DEREG)
        archivo.writestr('ACFTREF.txt', ACFTREF)
    return ruta_zip


def fila_de(aviones, matricula):
    return aviones.filter(aviones['matricula'] == matricula).to_dicts()


def test_el_registro_vigente_manda_sobre_la_baja(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    filas = fila_de(aviones, 'N100')

    assert len(filas) == 1
    assert filas[0]['fuente'] == 'vigente'
    assert filas[0]['anio_fabricacion'] == 2015
    assert filas[0]['fabricante'] == 'BOEING'
    assert filas[0]['asientos'] == 189


def test_sin_vigente_usa_la_baja_mas_reciente(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    filas = fila_de(aviones, 'N300BB')

    assert len(filas) == 1
    assert filas[0]['fuente'] == 'baja'
    assert filas[0]['anio_fabricacion'] == 2008


def test_anio_vacio_queda_nulo(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    assert fila_de(aviones, 'N200AA')[0]['anio_fabricacion'] is None


def test_no_incluye_datos_del_duenio(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    assert set(aviones.columns) == {'matricula', 'anio_fabricacion', 'fabricante', 'modelo', 'motores', 'asientos', 'fuente'}
