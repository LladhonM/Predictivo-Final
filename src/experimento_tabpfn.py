"""Experimento TabPFN-4 por API (pedido del usuario), con la misma validación walk-forward.

TabPFN recibe un contexto submuestreado; para separar el efecto del modelo del efecto de la muestra,
LightGBM se entrena con el MISMO contexto y también con la muestra completa, y los tres se evalúan
sobre los mismos vuelos de validación (lección del experimento #13 del tenis).

Uso:
  TABPFN_TOKEN=... .venv/bin/python src/experimento_tabpfn.py D programacion,avion_que_llega --solo-costo
  TABPFN_TOKEN=... .venv/bin/python src/experimento_tabpfn.py D programacion,avion_que_llega
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from tabpfn_client import TabPFNClassifier, estimate_cost

from experimentos import TAMANIO_ENTRENAMIENTO, fila_de_resultado, registrar
from modelado import (
    CATEGORICAS, OBJETIVOS, PLIEGUES, Cronometro, a_pandas, agregar_tasas, configurar_token_tabpfn, matriz_numerica, agregar_tasas_fuera_de_pliegue, cargar,
    categorias_de, columnas_de, entrenar_lightgbm, metricas, predecir_lightgbm, tablas_de_tasas,
)

# Costo verificado con estimate_cost (2026-12-13): 500k + 500k ≈ 2 M tokens por pliegue; 1,5 M + 2 M ≈ 17,8 M.
TAMANIO_CONTEXTO = 500_000
TAMANIO_VALIDACION = 500_000
# Con --validacion N se usa una validación más chica para cuidar los créditos.
# Presupuesto informado por el usuario: 40 millones de tokens utilizables en un mismo día.
PRESUPUESTO_TOKENS = 40_000_000
DIR_PREDICCIONES = Path(__file__).resolve().parents[1] / 'data' / 'processed' / 'predicciones_validacion'


def correr_pliegue(letra: str, bloques: list[str], pliegue: int, solo_costo: bool, tamanio_validacion: int = TAMANIO_VALIDACION) -> int:
    objetivo = OBJETIVOS[letra]
    columnas = columnas_de(bloques)
    anios = PLIEGUES[pliegue]
    contexto = agregar_tasas_fuera_de_pliegue(cargar(anios, objetivo, TAMANIO_CONTEXTO), anios, objetivo)
    tablas, media = tablas_de_tasas(anios, objetivo)
    validacion = agregar_tasas(cargar([pliegue], objetivo, tamanio_validacion), tablas, media)

    x_contexto = matriz_numerica(contexto, columnas, None)
    categorias = categorias_de(a_pandas(contexto, columnas))
    x_validacion = matriz_numerica(validacion, columnas, categorias)
    costo = estimate_cost(x_contexto, x_validacion)
    tokens = int(costo.estimated_cost)
    print(f'Pliegue {pliegue}: contexto {x_contexto.shape}, validación {x_validacion.shape}, costo estimado {tokens:,} tokens', flush=True)
    if solo_costo:
        return tokens

    y_validacion = validacion[objetivo].to_numpy()
    indices_categoricos = [i for i, c in enumerate(columnas) if c in CATEGORICAS]
    with Cronometro() as reloj:
        tabpfn = TabPFNClassifier(categorical_features_indices=indices_categoricos)
        tabpfn.fit(x_contexto, contexto[objetivo].to_numpy())
        p_tabpfn = tabpfn.predict_proba(x_validacion)[:, 1]
        resultado = metricas(y_validacion, p_tabpfn)
    registrar(fila_de_resultado('tabpfn', letra, 'tabpfn_api', bloques, pliegue, contexto, validacion, resultado, reloj.segundos))

    with Cronometro() as reloj:
        modelo, cats = entrenar_lightgbm(contexto, columnas, objetivo)
        resultado = metricas(y_validacion, predecir_lightgbm(modelo, cats, validacion, columnas))
    registrar(fila_de_resultado('tabpfn', letra, 'lightgbm_mismo_contexto', bloques, pliegue, contexto, validacion, resultado, reloj.segundos))

    completo = agregar_tasas_fuera_de_pliegue(cargar(anios, objetivo, TAMANIO_ENTRENAMIENTO), anios, objetivo)
    with Cronometro() as reloj:
        modelo, cats = entrenar_lightgbm(completo, columnas, objetivo)
        p_lightgbm = predecir_lightgbm(modelo, cats, validacion, columnas)
        resultado = metricas(y_validacion, p_lightgbm)
    registrar(fila_de_resultado('tabpfn', letra, 'lightgbm_muestra_completa', bloques, pliegue, completo, validacion, resultado, reloj.segundos))

    # Promedio TabPFN + LightGBM (lección de TP3) y predicciones guardadas para analizar después.
    resultado = metricas(y_validacion, (p_tabpfn + p_lightgbm) / 2)
    registrar(fila_de_resultado('tabpfn', letra, 'promedio_tabpfn_lightgbm', bloques, pliegue, completo, validacion, resultado, 0.0))
    validacion.select('id_vuelo', 'FlightDate', objetivo).with_columns(
        pl.Series('p_tabpfn', p_tabpfn), pl.Series('p_lightgbm', p_lightgbm),
    ).write_parquet(DIR_PREDICCIONES / f'validacion_{letra}_{pliegue}.parquet')
    return tokens


def main() -> None:
    configurar_token_tabpfn()
    DIR_PREDICCIONES.mkdir(parents=True, exist_ok=True)
    letra, bloques = sys.argv[1], sys.argv[2].split(',')
    solo_costo = '--solo-costo' in sys.argv
    tamanio_validacion = int(sys.argv[sys.argv.index('--validacion') + 1]) if '--validacion' in sys.argv else TAMANIO_VALIDACION
    total = 0
    for pliegue in PLIEGUES:
        total += correr_pliegue(letra, bloques, pliegue, solo_costo, tamanio_validacion)
    print(f'Tokens estimados en total: {total:,} (presupuesto {PRESUPUESTO_TOKENS:,})')


if __name__ == '__main__':
    main()
