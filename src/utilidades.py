"""Funciones chicas compartidas por varios scripts."""
import polars as pl


def vacio_a_nulo(columna: str) -> pl.Expr:
    """Recorta espacios y convierte el texto vacío en nulo (BTS y FAA rellenan con espacios o comillas vacías)."""
    recortado = pl.col(columna).cast(pl.Utf8).str.strip_chars()
    return pl.when(recortado == '').then(None).otherwise(recortado).alias(columna)
