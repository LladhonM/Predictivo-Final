"""Figuras de la selección de modelos a partir de reports/experimentos.csv (ablación por bloques y algoritmos)."""
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import polars as pl

from eda import COLOR_CANCELACION, COLOR_DEMORA, TEXTO_PRIMARIO, configurar_estilo, guardar
from experimentos import RUTA_RESULTADOS
from modelado import ORDEN_BLOQUES

NOMBRES_BLOQUES = {
    'historicas': 'Tasas históricas',
    'programacion': '+ Programación',
    'avion_que_llega': '+ Avión que llega',
    'congestion': '+ Congestión',
    'clima': '+ Clima',
    'avion_faa': '+ Registro FAA',
    'avisos_faa': '+ Avisos FAA',
}


def resultados_promediados(experimento: str) -> pl.DataFrame:
    """Log-loss media de los dos pliegues por configuración (última corrida de cada una)."""
    resultados = pl.read_csv(RUTA_RESULTADOS).filter(pl.col('experimento') == experimento)
    ultimos = resultados.unique(subset=['modelo', 'algoritmo', 'bloques', 'pliegue'], keep='last')
    return ultimos.group_by('modelo', 'algoritmo', 'bloques').agg(
        pl.col('log_loss').mean(), pl.col('pr_auc').mean(), pl.len().alias('pliegues'),
    )


def figura_ablacion() -> None:
    ablacion = resultados_promediados('ablacion')
    figura, ejes = plt.subplots(1, 2, figsize=(13, 4.8))
    for eje, (letra, color, titulo) in zip(ejes, (('D', COLOR_DEMORA, 'D: demora ≥ 15 min'), ('C', COLOR_CANCELACION, 'C: cancelación'))):
        del_modelo = ablacion.filter(pl.col('modelo') == letra)
        baseline = del_modelo.filter(pl.col('algoritmo') == 'baseline_tasa_historica')['log_loss']
        if baseline.is_empty():
            continue
        etiquetas, mejoras = [], []
        for cantidad in range(1, len(ORDEN_BLOQUES) + 1):
            bloques = '+'.join(ORDEN_BLOQUES[:cantidad])
            fila = del_modelo.filter((pl.col('algoritmo') == 'lightgbm') & (pl.col('bloques') == bloques))
            if fila.is_empty():
                continue
            etiquetas.append(NOMBRES_BLOQUES[ORDEN_BLOQUES[cantidad - 1]])
            mejoras.append(100 * (baseline[0] - fila['log_loss'][0]) / baseline[0])
        eje.plot(etiquetas, mejoras, color=color, linewidth=2, marker='o', markersize=8)
        for posicion, mejora in enumerate(mejoras):
            eje.annotate(f'{mejora:.1f}%', (posicion, mejora), xytext=(0, 8), textcoords='offset points',
                         ha='center', color=TEXTO_PRIMARIO, fontsize=9)
        eje.axhline(0, color='#9c9c9c', linewidth=1)
        eje.set_title(f'{titulo}: mejora de log-loss sobre el baseline', loc='left')
        eje.set_ylabel('% de mejora (media 2024 y 2025)')
        eje.tick_params(axis='x', rotation=30)
    figura.tight_layout()
    guardar(figura, '13_ablacion.png')


def main() -> None:
    configurar_estilo()
    figura_ablacion()
    with pl.Config(tbl_rows=60, fmt_str_lengths=90):
        print(resultados_promediados('ablacion').sort('modelo', 'log_loss'))


if __name__ == '__main__':
    main()
