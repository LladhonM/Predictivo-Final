"""Evaluación ÚNICA en la prueba (2026-01 a 2026-05): métricas contra el baseline, IC por bootstrap por días,
calibración, curvas PR, métricas de negocio con reglas fijas y SHAP por bloque.

Requiere haber corrido entrenar_modelo_final.py y aplicar_modelo.py.
Uso: .venv/bin/python src/evaluar_prueba.py
"""
import joblib
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import shap
from sklearn.metrics import balanced_accuracy_score, precision_recall_curve

from aplicar_modelo import DIR_MODELOS, RUTA_PREDICCIONES, cargar_prueba
from config import REPORTS
from eda import COLOR_CANCELACION, COLOR_DEMORA, COLOR_NEUTRO, TEXTO_PRIMARIO, configurar_estilo, guardar
from modelado import ANIOS_FINAL, BLOQUES, COLUMNA_BASELINE, SEMILLA, a_pandas, agregar_tasas, metricas, tablas_de_tasas

RUTA_REPORTE = REPORTS / 'evaluacion_prueba.md'
REPETICIONES_BOOTSTRAP = 300
# Reglas de negocio fijadas de antemano (no se ajustan en la prueba).
UMBRAL_ALERTA = 0.5
FRACCION_MAS_RIESGOSA = 0.10
TAMANIO_MUESTRA_SHAP = 20_000


def agregar_baselines(predicciones: pl.DataFrame) -> pl.DataFrame:
    """El baseline es la tasa histórica 2022–2025 por aerolínea × origen × hora × mes, para cada target."""
    prueba = cargar_prueba().select('id_vuelo', 'Reporting_Airline', 'Origin', 'hora_local', 'mes', 'ruta')
    for letra, objetivo in (('C', 'objetivo_cancelado'), ('D', 'objetivo_demorado')):
        tablas, media = tablas_de_tasas(ANIOS_FINAL, objetivo)
        con_tasa = agregar_tasas(prueba, {COLUMNA_BASELINE: tablas[COLUMNA_BASELINE]}, media)
        prueba = prueba.with_columns(con_tasa[COLUMNA_BASELINE].alias(f'baseline_{letra}'))
    return predicciones.with_columns(prueba['baseline_C'], prueba['baseline_D'])


def perdida_logaritmica_por_fila(y: pl.Expr, p: pl.Expr) -> pl.Expr:
    recortada = p.clip(1e-6, 1 - 1e-6)
    return -(y * recortada.log() + (1 - y) * (1 - recortada).log())


def intervalo_bootstrap_por_dias(datos: pl.DataFrame, columna_y: str, columna_modelo: str, columna_baseline: str) -> tuple[float, float, float]:
    """Diferencia de log-loss (modelo − baseline) con IC95 remuestreando días: los vuelos de un mismo día no son independientes."""
    por_dia = datos.group_by('FlightDate').agg(
        perdida_logaritmica_por_fila(pl.col(columna_y), pl.col(columna_modelo)).sum().alias('modelo'),
        perdida_logaritmica_por_fila(pl.col(columna_y), pl.col(columna_baseline)).sum().alias('baseline'),
        pl.len().alias('n'),
    )
    modelo, baseline, n = (por_dia[c].to_numpy() for c in ('modelo', 'baseline', 'n'))
    generador = np.random.default_rng(SEMILLA)
    diferencias = []
    for _ in range(REPETICIONES_BOOTSTRAP):
        dias = generador.integers(0, len(n), len(n))
        diferencias.append((modelo[dias].sum() - baseline[dias].sum()) / n[dias].sum())
    estimada = (modelo.sum() - baseline.sum()) / n.sum()
    return estimada, float(np.percentile(diferencias, 2.5)), float(np.percentile(diferencias, 97.5))


def metricas_de_negocio(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    alertas = p >= UMBRAL_ALERTA
    mas_riesgosos = p >= np.quantile(p, 1 - FRACCION_MAS_RIESGOSA)
    return {
        # El accuracy se reporta junto a su piso trivial (predecir siempre la clase mayoritaria).
        'accuracy': float(np.mean(alertas.astype(int) == y)),
        'accuracy_trivial': float(max(y.mean(), 1 - y.mean())),
        'balanced_accuracy': balanced_accuracy_score(y, alertas.astype(int)),
        'alertas_pct_vuelos': alertas.mean(),
        'precision_alertas': y[alertas].mean() if alertas.any() else float('nan'),
        'cobertura_alertas': y[alertas].sum() / y.sum(),
        'cobertura_decil_mas_riesgoso': y[mas_riesgosos].sum() / y.sum(),
        'tasa_en_decil_mas_riesgoso': y[mas_riesgosos].mean(),
    }


def figura_curvas(datos_c: pl.DataFrame, datos_d: pl.DataFrame) -> None:
    figura, ejes = plt.subplots(2, 2, figsize=(12, 9))
    for fila, (datos, columna_y, columna_p, columna_b, color, nombre) in enumerate((
        (datos_d, 'objetivo_demorado', 'p_demora_si_sale', 'baseline_D', COLOR_DEMORA, 'D: demora ≥ 15 min (si sale)'),
        (datos_c, 'objetivo_cancelado', 'p_cancelado', 'baseline_C', COLOR_CANCELACION, 'C: cancelación'),
    )):
        y = datos[columna_y].to_numpy()
        eje_pr, eje_cal = ejes[fila]
        for columna, etiqueta, color_linea in ((columna_p, 'Modelo', color), (columna_b, 'Baseline (tasa histórica)', COLOR_NEUTRO)):
            precision, cobertura, _ = precision_recall_curve(y, datos[columna].to_numpy())
            eje_pr.plot(cobertura, precision, color=color_linea, linewidth=2, label=etiqueta)
        eje_pr.set_title(f'{nombre}: precisión vs. cobertura', loc='left')
        eje_pr.set_xlabel('Cobertura (recall)')
        eje_pr.set_ylabel('Precisión')
        eje_pr.legend(frameon=False)

        deciles = datos.with_columns(pl.col(columna_p).qcut(10, labels=[str(i) for i in range(10)], allow_duplicates=True).alias('decil'))
        calibracion = deciles.group_by('decil').agg(pl.col(columna_p).mean().alias('predicha'), pl.col(columna_y).mean().alias('observada'))
        maximo = max(calibracion['predicha'].max(), calibracion['observada'].max())
        eje_cal.plot([0, maximo], [0, maximo], color=COLOR_NEUTRO, linewidth=1, linestyle='--')
        eje_cal.plot(calibracion.sort('predicha')['predicha'], calibracion.sort('predicha')['observada'],
                     color=color, linewidth=2, marker='o', markersize=8)
        eje_cal.set_title(f'{nombre}: calibración por deciles', loc='left')
        eje_cal.set_xlabel('Probabilidad predicha (media del decil)')
        eje_cal.set_ylabel('Frecuencia observada')
    figura.tight_layout()
    guardar(figura, '11_prueba_pr_y_calibracion.png')


def importancia_shap_por_bloque(letra: str, prueba: pl.DataFrame) -> pl.DataFrame:
    # TabPFN por API no admite SHAP de árboles: se explica con el LightGBM de respaldo, que usa las mismas features.
    artefacto = joblib.load(DIR_MODELOS / f'modelo_{letra}_lightgbm.joblib')
    muestra = agregar_tasas(prueba.sample(TAMANIO_MUESTRA_SHAP, seed=SEMILLA), artefacto['tablas_tasas'], artefacto['media_tasas'])
    tabla = a_pandas(muestra, artefacto['columnas'], artefacto['categorias'])
    valores = shap.TreeExplainer(artefacto['modelo']).shap_values(tabla)
    valores = valores[1] if isinstance(valores, list) else valores
    importancia = pl.DataFrame({'feature': artefacto['columnas'], 'shap_medio': np.abs(valores).mean(axis=0)})
    bloque_de = {columna: bloque for bloque, columnas in BLOQUES.items() for columna in columnas}
    return importancia.with_columns(pl.col('feature').replace_strict(bloque_de, default='otro').alias('bloque'))


def figura_shap(importancias: dict[str, pl.DataFrame]) -> list[str]:
    lineas = []
    figura, ejes = plt.subplots(1, 2, figsize=(13, 5))
    for eje, (letra, color) in zip(ejes, (('D', COLOR_DEMORA), ('C', COLOR_CANCELACION))):
        importancia = importancias.get(letra)
        if importancia is None or importancia.is_empty():
            continue
        top = importancia.sort('shap_medio', descending=True).head(12).sort('shap_medio')
        eje.barh(top['feature'], top['shap_medio'], color=color, height=0.6)
        eje.set_title(f'Modelo {letra}: |SHAP| medio (top 12)', loc='left')
        eje.grid(axis='y', visible=False)
        por_bloque = importancia.group_by('bloque').agg(pl.col('shap_medio').sum()).sort('shap_medio', descending=True)
        total = por_bloque['shap_medio'].sum()
        lineas.append(f'- Modelo {letra}, peso SHAP por bloque: ' + ', '.join(
            f"{b} {100 * v / total:.0f}%" for b, v in zip(por_bloque['bloque'], por_bloque['shap_medio'])))
    figura.tight_layout()
    guardar(figura, '12_shap.png')
    return lineas


def metricas_por_mes(datos: pl.DataFrame, columna_y: str, columna_p: str, columna_b: str) -> pl.DataFrame:
    filas = []
    con_mes = datos.with_columns(pl.col('FlightDate').dt.month().alias('mes'))
    for (mes,), grupo in con_mes.group_by('mes'):
        y = grupo[columna_y].to_numpy()
        modelo = metricas(y, grupo[columna_p].to_numpy())['log_loss']
        baseline = metricas(y, grupo[columna_b].to_numpy())['log_loss']
        filas.append({'mes': mes, 'vuelos': grupo.height, 'tasa': y.mean(), 'log_loss_modelo': modelo,
                      'log_loss_baseline': baseline, 'mejora_pct': 100 * (baseline - modelo) / baseline})
    return pl.DataFrame(filas).sort('mes')


def figura_por_mes(por_mes: dict[str, pl.DataFrame]) -> None:
    figura, ejes = plt.subplots(1, 2, figsize=(12, 4.2))
    nombres_meses = ['ene', 'feb', 'mar', 'abr', 'may']
    for eje, (letra, color, titulo) in zip(ejes, (('D', COLOR_DEMORA, 'D: demora'), ('C', COLOR_CANCELACION, 'C: cancelación'))):
        tabla = por_mes[letra]
        etiquetas = [nombres_meses[m - 1] for m in tabla['mes']]
        eje.bar(etiquetas, tabla['mejora_pct'], color=color, width=0.6)
        for posicion, (mejora, tasa) in enumerate(zip(tabla['mejora_pct'], tabla['tasa'])):
            eje.text(posicion, mejora, f'{mejora:.0f}%\n(tasa {tasa:.1%})', ha='center', va='bottom', fontsize=9, color=TEXTO_PRIMARIO)
        eje.set_title(f'{titulo}: mejora de log-loss sobre el baseline, por mes', loc='left')
        eje.set_ylabel('% de mejora')
        eje.grid(axis='x', visible=False)
    figura.tight_layout()
    guardar(figura, '14_prueba_por_mes.png')


def renglon_metricas(nombre: str, valores: dict) -> str:
    return f"| {nombre} | {valores['log_loss']:.4f} | {valores['pr_auc']:.3f} | {valores['roc_auc']:.3f} | {valores['brier']:.4f} |"


def main() -> None:
    configurar_estilo()
    predicciones = agregar_baselines(pl.read_parquet(RUTA_PREDICCIONES))
    datos_c = predicciones
    datos_d = predicciones.filter(pl.col('objetivo_demorado').is_not_null())
    lineas = ['# Evaluación en la prueba (2026-01 a 2026-05) — única mirada', '',
              f'Vuelos: {datos_c.height:,} (C); {datos_d.height:,} que salieron (D).', '']
    for letra, datos, columna_y, columna_p in (('D', datos_d, 'objetivo_demorado', 'p_demora_si_sale'),
                                               ('C', datos_c, 'objetivo_cancelado', 'p_cancelado')):
        y = datos[columna_y].to_numpy()
        modelo = metricas(y, datos[columna_p].to_numpy())
        baseline = metricas(y, datos[f'baseline_{letra}'].to_numpy())
        diferencia, inferior, superior = intervalo_bootstrap_por_dias(datos, columna_y, columna_p, f'baseline_{letra}')
        negocio = metricas_de_negocio(y, datos[columna_p].to_numpy())
        lineas += [
            f'## Modelo {letra} (tasa observada {y.mean():.2%})', '',
            '| | Log-loss | PR-AUC | ROC-AUC | Brier |', '|---|---|---|---|---|',
            renglon_metricas('Baseline (tasa histórica)', baseline), renglon_metricas('Modelo', modelo), '',
            f'Diferencia de log-loss (modelo − baseline): {diferencia:.4f}, IC95 por días [{inferior:.4f}; {superior:.4f}]; '
            f'mejora relativa {100 * (baseline["log_loss"] - modelo["log_loss"]) / baseline["log_loss"]:.1f}%.', '',
            f'Accuracy con umbral {UMBRAL_ALERTA}: {negocio["accuracy"]:.1%} (piso trivial {negocio["accuracy_trivial"]:.1%}); '
            f'balanced accuracy {negocio["balanced_accuracy"]:.1%}.', '',
            f'Negocio — alerta si P ≥ {UMBRAL_ALERTA}: se alerta el {negocio["alertas_pct_vuelos"]:.1%} de los vuelos, '
            f'precisión {negocio["precision_alertas"]:.1%}, cobertura {negocio["cobertura_alertas"]:.1%}. '
            f'El {FRACCION_MAS_RIESGOSA:.0%} más riesgoso concentra el {negocio["cobertura_decil_mas_riesgoso"]:.1%} de los casos '
            f'(tasa {negocio["tasa_en_decil_mas_riesgoso"]:.1%} contra {y.mean():.1%}).', '',
        ]
    # Referencia: los componentes por separado. NO se usaron para elegir (la elección se hizo en validación).
    lineas += ['## Referencia: componentes por separado (no se usaron para elegir)', '',
               '| Modelo | Log-loss | PR-AUC |', '|---|---|---|']
    for nombre, datos, columna_y, columna_p in (
        ('C · TabPFN solo', datos_c, 'objetivo_cancelado', 'p_C'),
        ('C · LightGBM solo', datos_c, 'objetivo_cancelado', 'p_C_lightgbm'),
        ('D · LightGBM solo', datos_d, 'objetivo_demorado', 'p_D_lightgbm'),
    ):
        valores = metricas(datos[columna_y].to_numpy(), datos[columna_p].to_numpy())
        lineas.append(f"| {nombre} | {valores['log_loss']:.4f} | {valores['pr_auc']:.3f} |")
    lineas.append('')
    figura_curvas(datos_c, datos_d)
    por_mes = {'D': metricas_por_mes(datos_d, 'objetivo_demorado', 'p_demora_si_sale', 'baseline_D'),
               'C': metricas_por_mes(datos_c, 'objetivo_cancelado', 'p_cancelado', 'baseline_C')}
    figura_por_mes(por_mes)
    lineas += ['## Por mes', '']
    for letra, tabla in por_mes.items():
        for fila in tabla.iter_rows(named=True):
            lineas.append(f"- {letra} mes {fila['mes']}: tasa {fila['tasa']:.2%}, log-loss {fila['log_loss_modelo']:.4f} "
                          f"vs baseline {fila['log_loss_baseline']:.4f} ({fila['mejora_pct']:.1f}% de mejora).")
    lineas.append('')
    prueba = cargar_prueba()
    importancias = {'D': importancia_shap_por_bloque('D', prueba.filter(pl.col('objetivo_demorado').is_not_null())),
                    'C': importancia_shap_por_bloque('C', prueba)}
    lineas += ['## SHAP', ''] + figura_shap(importancias)
    RUTA_REPORTE.write_text('\n'.join(lineas) + '\n', encoding='utf-8')
    print('\n'.join(lineas))


if __name__ == '__main__':
    main()
