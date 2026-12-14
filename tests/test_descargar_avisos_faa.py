from datetime import datetime, timezone

from descargar_avisos_faa import parsear_lista

# Fragmento real de la lista del 2023-07-15.
HTML_DE_PRUEBA = '''
<tr> <td> <a href="/adv/adv_otherdis?adv_date=07152023&advn=1">001</a> </td> <td>EWR/ZNY</td>
<td>07/15/23</td> <td>CDM GROUND STOP</td> <td>07/15/23 00:07</td> </tr>
<tr> <td> <a href="/adv/adv_otherdis?adv_date=07152023&advn=95">095</a> </td> <td>JFK/ZNY</td>
<td>07/15/23</td> <td>CDM GROUND DELAY PROGRAM</td> <td>07/15/23 17:03</td> </tr>
'''


def test_parsea_aeropuerto_titulo_y_hora_utc():
    avisos = parsear_lista(HTML_DE_PRUEBA)

    assert len(avisos) == 2
    assert avisos[1]['numero'] == 95
    assert avisos[1]['aeropuerto'] == 'JFK'
    assert avisos[1]['titulo'] == 'CDM GROUND DELAY PROGRAM'
    assert avisos[1]['envio_utc'] == datetime(2023, 7, 15, 17, 3, tzinfo=timezone.utc)
