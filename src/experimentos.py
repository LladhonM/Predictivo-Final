"""Experimentos de selección con validación walk-forward (2024 y 2025). Cada resultado se agrega a reports/experimentos.csv.

Uso:
  .venv/bin/python src/experimentos.py ablacion C
  .venv/bin/python src/experimentos.py algoritmos D programacion,avion_que_llega,congestion
  .venv/bin/python src/experimentos.py resumen
"""
import csv
import json
import sys
from datetime import datetime

import polars as pl

from config import REPORTS
from modelado import (
    COLUMNA_BASELINE, OBJETIVOS, ORDEN_BLOQUES, PLIEGUES, Cronometro, agregar_tasas, agregar_tasas_fuera_de_pliegue,
    cargar, columnas_de,
    entrenar_catboost, entrenar_lightgbm, entrenar_logistica, metricas, predecir_lightgbm, predecir_logistica,
    preparar_catboost,
    tablas_de_tasas,
)

# Muestras fijas (misma semilla) para que todos los experimentos se comparen sobre los mismos vuelos.
TAMANIO_ENTRENAMIENTO = 1_500_000
TAMANIO_VALIDACION = 2_000_000
RUTA_RESULTADOS = REPORTS / 'experimentos.csv'
# Criterio GO/NO-GO (spec §6.3): mejora en los dos pliegues y mejora relativa media ≥ 0,1%.
MEJORA_RELATIVA_MINIMA = 0.001


def datos_del_pliegue(anio_validacion: int, objetivo: str) -> tuple[pl.DataFrame, pl.DataFrame]:
    anios_entrenamiento = PLIEGUES[anio_validacion]
    tablas, media = tablas_de_tasas(anios_entrenamiento, objetivo)
    entrenamiento = agregar_tasas_fuera_de_pliegue(cargar(anios_entrenamiento, objetivo, TAMANIO_ENTRENAMIENTO), anios_entrenamiento, objetivo)
    validacion = agregar_tasas(cargar([anio_validacion], objetivo, TAMANIO_VALIDACION), tablas, media)
    return entrenamiento, validacion


def registrar(fila: dict) -> None:
    existe = RUTA_RESULTADOS.exists()
    with open(RUTA_RESULTADOS, 'a', newline='', encoding='utf-8') as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(fila))
        if not existe:
            escritor.writeheader()
        escritor.writerow(fila)
    print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in fila.items()}, flush=True)


def fila_de_resultado(experimento, modelo, algoritmo, bloques, pliegue, entrenamiento, validacion, resultado, segundos, iteraciones=None):
    return {
        'momento': datetime.now().isoformat(timespec='seconds'), 'experimento': experimento, 'modelo': modelo,
        'algoritmo': algoritmo, 'bloques': '+'.join(bloques), 'pliegue': pliegue,
        'n_entrenamiento': entrenamiento.height, 'n_validacion': validacion.height,
        **resultado, 'segundos': round(segundos, 1), 'iteraciones': iteraciones,
    }


def correr_lightgbm(modelo_letra, bloques, pliegue, entrenamiento, validacion, experimento, parametros=None):
    objetivo = OBJETIVOS[modelo_letra]
    columnas = columnas_de(bloques)
    with Cronometro() as reloj:
        modelo, categorias = entrenar_lightgbm(entrenamiento, columnas, objetivo, parametros)
        probabilidades = predecir_lightgbm(modelo, categorias, validacion, columnas)
    resultado = metricas(validacion[objetivo].to_numpy(), probabilidades)
    registrar(fila_de_resultado(experimento, modelo_letra, 'lightgbm', bloques, pliegue, entrenamiento, validacion,
                                resultado, reloj.segundos, modelo.best_iteration_))
    return probabilidades


def ablacion(modelo_letra: str) -> None:
    """Baseline y LightGBM agregando un bloque de información por vez (spec §6.1)."""
    objetivo = OBJETIVOS[modelo_letra]
    for pliegue in PLIEGUES:
        entrenamiento, validacion = datos_del_pliegue(pliegue, objetivo)
        baseline = metricas(validacion[objetivo].to_numpy(), validacion[COLUMNA_BASELINE].to_numpy())
        registrar(fila_de_resultado('ablacion', modelo_letra, 'baseline_tasa_historica', ['historicas'], pliegue,
                                    entrenamiento, validacion, baseline, 0.0))
        for cantidad in range(1, len(ORDEN_BLOQUES) + 1):
            correr_lightgbm(modelo_letra, ORDEN_BLOQUES[:cantidad], pliegue, entrenamiento, validacion, 'ablacion')


def algoritmos(modelo_letra: str, bloques: list[str], parametros: dict | None = None) -> None:
    """Compara logística, LightGBM y CatBoost con el mismo conjunto de features."""
    objetivo = OBJETIVOS[modelo_letra]
    columnas = columnas_de(bloques)
    for pliegue in PLIEGUES:
        entrenamiento, validacion = datos_del_pliegue(pliegue, objetivo)
        y_validacion = validacion[objetivo].to_numpy()

        with Cronometro() as reloj:
            logistica = entrenar_logistica(entrenamiento, columnas, objetivo)
            resultado = metricas(y_validacion, predecir_logistica(logistica, validacion, columnas))
        registrar(fila_de_resultado('algoritmos', modelo_letra, 'logistica', bloques, pliegue, entrenamiento, validacion, resultado, reloj.segundos))

        p_lightgbm = correr_lightgbm(modelo_letra, bloques, pliegue, entrenamiento, validacion, 'algoritmos', parametros)

        with Cronometro() as reloj:
            catboost = entrenar_catboost(entrenamiento, columnas, objetivo)
            p_catboost = catboost.predict_proba(preparar_catboost(validacion, columnas))[:, 1]
            resultado = metricas(y_validacion, p_catboost)
        registrar(fila_de_resultado('algoritmos', modelo_letra, 'catboost', bloques, pliegue, entrenamiento, validacion,
                                    resultado, reloj.segundos, catboost.get_best_iteration()))

        # Promedio simple de las dos probabilidades (lección de TP3: combinar bases diversas).
        resultado = metricas(y_validacion, (p_lightgbm + p_catboost) / 2)
        registrar(fila_de_resultado('algoritmos', modelo_letra, 'promedio_lightgbm_catboost', bloques, pliegue,
                                    entrenamiento, validacion, resultado, 0.0))


# Exploración de hiperparámetros y tamaño de muestra (pliegue 2025), con todos los bloques.
CONFIGURACIONES_AJUSTE = {
    'base': {},
    'hojas_63': {'num_leaves': 63},
    'hojas_255': {'num_leaves': 255},
    'hojas_255_min1000': {'num_leaves': 255, 'min_child_samples': 1000},
    'lr_002_hojas_255': {'num_leaves': 255, 'learning_rate': 0.02},
}
TAMANIOS_CURVA = [500_000, 1_500_000, 4_000_000]


def ajuste(modelo_letra: str, pliegue: int = 2025) -> None:
    """Hiperparámetros con la muestra estándar y curva de aprendizaje con la configuración base."""
    objetivo = OBJETIVOS[modelo_letra]
    bloques = ORDEN_BLOQUES
    entrenamiento, validacion = datos_del_pliegue(pliegue, objetivo)
    for nombre, parametros in CONFIGURACIONES_AJUSTE.items():
        correr_lightgbm(modelo_letra, bloques, pliegue, entrenamiento, validacion, f'ajuste_{nombre}', parametros)
    anios = PLIEGUES[pliegue]
    for tamanio in TAMANIOS_CURVA:
        if tamanio == TAMANIO_ENTRENAMIENTO:
            continue
        muestra = agregar_tasas_fuera_de_pliegue(cargar(anios, objetivo, tamanio), anios, objetivo)
        correr_lightgbm(modelo_letra, bloques, pliegue, muestra, validacion, f'curva_{tamanio}')


def comparar(modelo_letra: str, conjuntos: list[list[str]]) -> None:
    """LightGBM con varios conjuntos de bloques en los dos pliegues (selección hacia atrás tras un NO-GO)."""
    objetivo = OBJETIVOS[modelo_letra]
    for pliegue in PLIEGUES:
        entrenamiento, validacion = datos_del_pliegue(pliegue, objetivo)
        for bloques in conjuntos:
            correr_lightgbm(modelo_letra, bloques, pliegue, entrenamiento, validacion, 'seleccion_bloques')


def resumen() -> pl.DataFrame:
    """Media por configuración en los dos pliegues y veredicto GO/NO-GO contra el paso anterior de la ablación."""
    resultados = pl.read_csv(RUTA_RESULTADOS)
    ultimos = resultados.unique(subset=['experimento', 'modelo', 'algoritmo', 'bloques', 'pliegue'], keep='last')
    por_pliegue = ultimos.pivot(on='pliegue', index=['experimento', 'modelo', 'algoritmo', 'bloques'], values='log_loss')
    columnas_pliegues = [str(p) for p in PLIEGUES]
    tabla = por_pliegue.with_columns(pl.mean_horizontal(columnas_pliegues).alias('log_loss_media'))
    with pl.Config(tbl_rows=60, tbl_cols=12, fmt_str_lengths=80):
        print(tabla.sort(['experimento', 'modelo', 'log_loss_media'], descending=[False, False, True]))
    return tabla


def main() -> None:
    comando = sys.argv[1]
    if comando == 'ablacion':
        ablacion(sys.argv[2])
    elif comando == 'algoritmos':
        parametros = json.loads(sys.argv[4]) if len(sys.argv) > 4 else None
        algoritmos(sys.argv[2], sys.argv[3].split(','), parametros)
    elif comando == 'ajuste':
        ajuste(sys.argv[2])
    elif comando == 'comparar':
        comparar(sys.argv[2], [conjunto.split(',') for conjunto in sys.argv[3].split(';')])
    elif comando == 'resumen':
        resumen()
    else:
        raise ValueError(f'Comando desconocido: {comando}. Se esperaba ablacion, algoritmos o resumen')


if __name__ == '__main__':
    main()
