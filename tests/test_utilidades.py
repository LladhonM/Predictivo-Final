import polars as pl

from utilidades import vacio_a_nulo


def test_vacio_a_nulo_recorta_espacios_y_anula_vacios():
    df = pl.DataFrame({'texto': ['  N100 ', '', '   ', None]})

    resultado = df.select(vacio_a_nulo('texto'))['texto'].to_list()

    assert resultado == ['N100', None, None, None]
