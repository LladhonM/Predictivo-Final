### Leakage Findings

#### 1. `src/features.py` — `features_avion_que_llega` (`tramos_del_dia`)
- **Severity:** **Critical**
- **Scenario:** `tramos_del_dia = pl.len().over(['Tail_Number', 'FlightDate'])` counts all legs of that aircraft on `FlightDate`, including legs *after* cutoff `T`. Because `cadena` filters `Tail_Number.is_not_null()` and BTS nulls `Tail_Number` on cancelled flights (and records post-swap tails), whenever a flight is cancelled or heavily delayed and later legs are cancelled or swapped to another aircraft, `tramos_del_dia` drops—directly leaking post-`T` disruptions and the target itself into validation/test features.
- **Fix:** Remove `tramos_del_dia`. (Keep `tramo_del_dia` if desired, noting it still reflects pre-`T` same-day null-tail cancellations.)

#### 2. `src/modelado.py` — `tablas_de_tasas`, `agregar_tasas`, `entrenar_lightgbm`, `entrenar_catboost`
- **Severity:** **Critical** *(intra-training & early-stopping leakage; outer val/test labels are not leaked)*
- **Scenario:** `tablas_de_tasas` computes target rates in-sample over 100% of the training fold (`anios`). Joining them back onto `entrenamiento` leaks each training row's own label (and later training years) into its `tasa_*` features, and leaks the last 10% early-stopping split (`parada`) targets into `eval_set` because `separar_para_parada_temprana` splits *after* `agregar_tasas`. Trees overfit high-cardinality `tasa_aerolinea_origen_hora_mes`, and early stopping is biased.
- **Fix:** Split `ajuste`/`parada` before computing rates; fit `tablas_de_tasas` strictly on `ajuste` to score `parada`, and use out-of-fold or strictly expanding-time encoding within `ajuste`.

#### 3. `src/features.py` — `preparar_vuelos` (`salida_real_utc`)
- **Severity:** **Minor** *(direct violation of design rule 1)*
- **Scenario:** `pl.when(pl.col('Cancelled') == 0).then(salida_prog_utc + demora_salida)` uses other flights' `Cancelled` flag. If a flight pushes back before `T` (recording `DepDelay`), returns to gate, and cancels *after* `T`, nulling its `salida_real_utc` leaks that post-`T` cancellation into `features_avion_que_llega` (`salio`), `features_congestion`, and `features_aerolinea`.
- **Fix:** Define `salida_real_utc` as `pl.col('salida_prog_utc') + demora_salida` without checking `Cancelled` (BTS already leaves `DepDelay` null if the aircraft never left the gate).

#### 4. `src/features.py` — `features_congestion`, `features_aerolinea`, `unir_en_el_corte`, `features_clima`
- **Severity:** **Minor**
- **Scenario:**
  - *Self-leakage:* `salidas` includes the target flight itself; any row with corrupt/extreme `DepDelay <= -120` min has `salida_real_utc <= corte_utc` and folds its own target (`DepDelay`, `>=15`) into its congestion/airline stats.
  - *Ties at `T` & METAR lag:* `join_asof(..., strategy='backward')` is right-closed (`<= corte_utc`), admitting events at exact `T` (unlike strict `< corte` in `features_avion_que_llega`) and METARs whose observation timestamp `momento_utc` precedes public dissemination by 1–5 minutes.
- **Fix:** Filter/cap implausible `DepDelay <= -120` (or exclude self when aggregating), and query `join_asof` at `corte_utc - 1us` (or `corte_utc - 5m` for METARs).

#### 5. `src/construir_features.py` — `modelos_frecuentes` & `features_avion_faa`
- **Severity:** **Minor**
- **Scenario:** `modelos_frecuentes` (and `RUTA_AEROPUERTOS_PRINCIPALES`) are computed once globally over `ANIOS_SELECCION_AEROPUERTOS`. If that spans `2022–2025`, walk-forward folds validating on `2024` and `2025` use future fleet/airport frequencies. Similarly, `features_avion_faa` joins a static FAA registry snapshot, so reassigned tails can inherit future aircraft metadata (severity: **none** for target leakage, minor temporal noise).
- **Fix:** Compute top-25 models inside each fold's training years (or restrict selection to `2022–2023`).

---

### Checked and Found Correct
- **Time zones & `2400`:** `minutos_desde_medianoche` maps `2400` to next-day `00:00`; `local_a_utc` converts per zone using `ambiguous='earliest'` (conservative on DST fall-back); elapsed/delay arithmetic executes in UTC.
- **Previous-leg censoring (`previo_estado`, `previo_atraso_conocido`):** Strict `< corte` inequalities prevent post-`T` arrival/departure times from leaking and expose only the elapsed delay lower bound when still on the ground.
- **Destination features:** Congestion, METAR, and FAA advisories for `Dest` all align against the origin flight's `corte_utc` in UTC with backward `join_asof` and bounded tolerances.
- **Schedule & calendar features:** `programadas_2h` and `programadas_misma_hora_origen` count over all `vuelos` (including null-tail/cancelled flights); `dias_al_feriado` uses a deterministic US holiday calendar (`forward` join is leak-free).
- **FAA advisories:** Aggregated on public `envio_utc` via backward `join_asof` within `6h`.
- **Year-boundary context:** `DIAS_DE_CONTEXTO = 2` loads only Dec 30–31 of `anio - 1` (strictly historical; Dec 31 late-night western flights only miss Jan 1 eastern context, not leakage).
- **Sampling & sklearn/LGBM preprocessing:** Hash sampling uses pre-`T` keys (`id_vuelo`, `FlightDate`); `SimpleImputer`, `StandardScaler`, `OneHotEncoder`, and LightGBM category levels fit solely on training (`ajuste`); `eda_*` and `objetivo_*` columns are excluded from `BLOQUES`.
