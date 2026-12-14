# Evaluación en la prueba (2026-01 a 2026-05) — única mirada

Vuelos: 1,780,533 (C); 1,758,008 que salieron (D).

## Modelo D (tasa observada 21.45%)

| | Log-loss | PR-AUC | ROC-AUC | Brier |
|---|---|---|---|---|
| Baseline (tasa histórica) | 0.4921 | 0.342 | 0.661 | 0.1590 |
| Modelo | 0.3617 | 0.694 | 0.835 | 0.1095 |

Diferencia de log-loss (modelo − baseline): -0.1304, IC95 por días [-0.1369; -0.1237]; mejora relativa 26.5%.

Accuracy con umbral 0.5: 85.6% (piso trivial 78.5%); balanced accuracy 71.6%.

Negocio — alerta si P ≥ 0.5: se alerta el 13.0% de los vuelos, precisión 77.2%, cobertura 46.9%. El 10% más riesgoso concentra el 39.3% de los casos (tasa 84.4% contra 21.5%).

## Modelo C (tasa observada 1.27%)

| | Log-loss | PR-AUC | ROC-AUC | Brier |
|---|---|---|---|---|
| Baseline (tasa histórica) | 0.0664 | 0.024 | 0.687 | 0.0125 |
| Modelo | 0.0361 | 0.528 | 0.939 | 0.0082 |

Diferencia de log-loss (modelo − baseline): -0.0303, IC95 por días [-0.0452; -0.0185]; mejora relativa 45.6%.

Accuracy con umbral 0.5: 99.0% (piso trivial 98.7%); balanced accuracy 65.1%.

Negocio — alerta si P ≥ 0.5: se alerta el 0.5% de los vuelos, precisión 81.1%, cobertura 30.3%. El 10% más riesgoso concentra el 82.6% de los casos (tasa 10.4% contra 1.3%).

## Referencia: componentes por separado (no se usaron para elegir)

| Modelo | Log-loss | PR-AUC |
|---|---|---|
| C · TabPFN solo | 0.0359 | 0.532 |
| C · LightGBM solo | 0.0377 | 0.497 |
| D · LightGBM solo | 0.3628 | 0.692 |

## Por mes

- D mes 1: tasa 20.10%, log-loss 0.3583 vs baseline 0.4867 (26.4% de mejora).
- D mes 2: tasa 19.74%, log-loss 0.3583 vs baseline 0.4759 (24.7% de mejora).
- D mes 3: tasa 24.71%, log-loss 0.3821 vs baseline 0.5323 (28.2% de mejora).
- D mes 4: tasa 19.96%, log-loss 0.3458 vs baseline 0.4714 (26.6% de mejora).
- D mes 5: tasa 22.34%, log-loss 0.3633 vs baseline 0.4915 (26.1% de mejora).
- C mes 1: tasa 2.38%, log-loss 0.0474 vs baseline 0.1141 (58.4% de mejora).
- C mes 2: tasa 1.21%, log-loss 0.0304 vs baseline 0.0659 (53.9% de mejora).
- C mes 3: tasa 1.80%, log-loss 0.0567 vs baseline 0.0943 (39.8% de mejora).
- C mes 4: tasa 0.51%, log-loss 0.0227 vs baseline 0.0311 (27.2% de mejora).
- C mes 5: tasa 0.55%, log-loss 0.0240 vs baseline 0.0328 (26.9% de mejora).

## SHAP

- Modelo D, peso SHAP por bloque: avion_que_llega 37%, congestion 18%, programacion 17%, historicas 11%, clima 8%, avion_faa 4%, avisos_faa 4%
- Modelo C, peso SHAP por bloque: congestion 31%, programacion 20%, historicas 18%, avion_que_llega 15%, clima 14%, avisos_faa 2%
