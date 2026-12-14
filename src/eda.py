"""EDA: figuras para la presentación (reports/figuras/) y cifras clave (reports/eda_numeros.md).

Usa todo el período 2022-01 a 2026-05 de los vuelos que salen de los 30 aeropuertos.
"""
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import polars as pl

from config import DATA_PROCESSED, DIR_BTS_PARQUET, REPORTS, RUTA_AEROPUERTOS_PRINCIPALES

DIR_FEATURES = DATA_PROCESSED / 'features'
DIR_FIGURAS = REPORTS / 'figuras'
RUTA_NUMEROS = REPORTS / 'eda_numeros.md'

# Paleta validada de la skill dataviz (modo claro): azul = demora, naranja = cancelación.
COLOR_DEMORA = '#257de0'
COLOR_CANCELACION = '#f47230'
COLOR_NEUTRO = '#a39e93'
# Paleta de la presentación (tablero de partidas): grafito, ámbar y tarjetas crema. Validada con la skill dataviz.
FONDO_TARJETA = '#F4EEE1'
GRAFITO = '#1B1D21'
TEXTO_PRIMARIO = GRAFITO
TEXTO_SECUNDARIO = '#5c5a55'
COLOR_GRILLA = '#e2dacb'

ESTADOS_PREVIO = {
    'aterrizo': 'Ya aterrizó',
    'en_vuelo': 'En vuelo',
    'por_salir': 'Todavía no le toca salir',
    'sin_previo': 'Primer vuelo del día',
    'demorado_en_tierra': 'Debía salir y no salió',
}
CAUSAS_DEMORA = {
    'LateAircraftDelay': 'Avión que llega tarde',
    'CarrierDelay': 'Aerolínea',
    'NASDelay': 'Sistema aéreo (NAS)',
    'WeatherDelay': 'Clima extremo',
    'SecurityDelay': 'Seguridad',
}


def configurar_estilo() -> None:
    plt.rcParams.update({
        'figure.dpi': 200, 'savefig.bbox': 'tight', 'font.size': 11,
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.edgecolor': COLOR_NEUTRO, 'axes.labelcolor': TEXTO_SECUNDARIO,
        'xtick.color': TEXTO_SECUNDARIO, 'ytick.color': TEXTO_SECUNDARIO,
        'axes.titlecolor': TEXTO_PRIMARIO, 'axes.titlesize': 13, 'axes.titleweight': 'bold',
        'axes.grid': True, 'grid.color': COLOR_GRILLA, 'grid.linewidth': 0.8, 'axes.axisbelow': True,
        'figure.facecolor': FONDO_TARJETA, 'axes.facecolor': FONDO_TARJETA, 'savefig.facecolor': FONDO_TARJETA,
    })


def guardar(figura, nombre: str) -> None:
    figura.savefig(DIR_FIGURAS / nombre, facecolor=FONDO_TARJETA)
    plt.close(figura)


def vuelos_con_features() -> pl.LazyFrame:
    """La misma población del modelado: sin cadenas del avión inconsistentes (artefacto de cambios de avión)."""
    return pl.scan_parquet(DIR_FEATURES / '*.parquet').filter(~pl.col('cadena_inconsistente'))


def tasas(agrupado) -> list[pl.Expr]:
    return [
        pl.len().alias('vuelos'),
        (pl.col('objetivo_demorado').mean() * 100).alias('pct_demorados'),
        (pl.col('objetivo_cancelado').mean() * 100).alias('pct_cancelados'),
    ]


def figura_tasas_por_mes(numeros: list[str]) -> None:
    mensual = (
        vuelos_con_features().group_by(pl.col('FlightDate').dt.truncate('1mo').alias('mes'))
        .agg(tasas(None)).sort('mes').collect()
    )
    figura, (arriba, abajo) = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    arriba.plot(mensual['mes'], mensual['pct_demorados'], color=COLOR_DEMORA, linewidth=2)
    arriba.set_title('% de vuelos que salen con 15 min o más de demora (entre los que salen)', loc='left')
    abajo.plot(mensual['mes'], mensual['pct_cancelados'], color=COLOR_CANCELACION, linewidth=2)
    abajo.set_title('% de vuelos cancelados', loc='left')
    pico = mensual.sort('pct_cancelados', descending=True).row(0, named=True)
    abajo.annotate(f"{pico['mes']:%b %Y}: {pico['pct_cancelados']:.1f}%", (pico['mes'], pico['pct_cancelados']),
                   xytext=(15, -5), textcoords='offset points', color=TEXTO_PRIMARIO, fontsize=10)
    guardar(figura, '01_tasas_por_mes.png')
    numeros.append(f"- Mes con más cancelaciones: {pico['mes']:%Y-%m} ({pico['pct_cancelados']:.1f}%).")
    numeros.append(f"- Demora mensual entre {mensual['pct_demorados'].min():.1f}% y {mensual['pct_demorados'].max():.1f}%.")


def figura_demora_por_hora(numeros: list[str]) -> None:
    por_hora = (
        vuelos_con_features().filter(pl.col('hora_local').is_between(5, 23))
        .group_by('hora_local').agg(tasas(None)).sort('hora_local').collect()
    )
    figura, eje = plt.subplots(figsize=(11, 4.2))
    eje.bar(por_hora['hora_local'], por_hora['pct_demorados'], color=COLOR_DEMORA, width=0.8, edgecolor='white', linewidth=2)
    eje.set_title('La demora se acumula a lo largo del día: % demorados por hora local de salida', loc='left')
    eje.set_xlabel('Hora local programada de salida')
    eje.set_ylabel('% demorados')
    eje.set_xticks(por_hora['hora_local'].to_list())
    guardar(figura, '02_demora_por_hora.png')
    manana = por_hora.filter(pl.col('hora_local') == 6)['pct_demorados'][0]
    noche = por_hora.filter(pl.col('hora_local') == 19)['pct_demorados'][0]
    numeros.append(f'- Demora a las 6 h: {manana:.1f}%; a las 19 h: {noche:.1f}%.')


def figura_estado_del_avion(numeros: list[str]) -> None:
    por_estado = vuelos_con_features().group_by('previo_estado').agg(tasas(None)).collect()
    por_estado = por_estado.with_columns(pl.col('previo_estado').replace_strict(ESTADOS_PREVIO).alias('etiqueta'))
    por_estado = por_estado.sort('pct_demorados')
    figura, (izquierda, derecha) = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    izquierda.barh(por_estado['etiqueta'], por_estado['pct_demorados'], color=COLOR_DEMORA, height=0.6)
    izquierda.set_title('% demorados', loc='left')
    derecha.barh(por_estado['etiqueta'], por_estado['pct_cancelados'], color=COLOR_CANCELACION, height=0.6)
    derecha.set_title('% cancelados', loc='left')
    for eje, columna in ((izquierda, 'pct_demorados'), (derecha, 'pct_cancelados')):
        for posicion, valor in enumerate(por_estado[columna]):
            eje.text(valor, posicion, f' {valor:.1f}%', va='center', color=TEXTO_PRIMARIO, fontsize=10)
        eje.grid(axis='y', visible=False)
    figura.suptitle('Dos horas antes: ¿dónde está el avión que va a hacer el vuelo?', x=0.01, ha='left',
                    fontsize=14, fontweight='bold', color=TEXTO_PRIMARIO)
    figura.tight_layout()
    guardar(figura, '03_estado_del_avion.png')
    for fila in por_estado.sort('pct_demorados', descending=True).iter_rows(named=True):
        numeros.append(f"- Avión «{fila['etiqueta']}»: {fila['vuelos']:,} vuelos, {fila['pct_demorados']:.1f}% demorados, {fila['pct_cancelados']:.2f}% cancelados.")


def figura_atraso_conocido(numeros: list[str]) -> None:
    tramos = [-1000, 0, 15, 30, 45, 60, 90, 120, 180, 10_000]
    etiquetas = ['≤0', '1–15', '16–30', '31–45', '46–60', '61–90', '91–120', '121–180', '>180']
    por_atraso = (
        vuelos_con_features().filter(pl.col('previo_atraso_conocido').is_not_null())
        .with_columns(pl.col('previo_atraso_conocido').cut(tramos[1:-1], labels=etiquetas).alias('tramo'))
        .group_by('tramo').agg(tasas(None)).collect()
        .with_columns(pl.col('tramo').cast(pl.Utf8))
    )
    orden = {etiqueta: indice for indice, etiqueta in enumerate(etiquetas)}
    por_atraso = por_atraso.with_columns(pl.col('tramo').replace_strict(orden).alias('orden')).sort('orden')
    figura, eje = plt.subplots(figsize=(11, 4.2))
    eje.plot(por_atraso['tramo'], por_atraso['pct_demorados'], color=COLOR_DEMORA, linewidth=2, marker='o', markersize=8)
    eje.set_title('Cuanto más atraso conocido trae el avión, más probable la demora', loc='left')
    eje.set_xlabel('Atraso conocido del avión que llega, en el corte (minutos)')
    eje.set_ylabel('% demorados')
    guardar(figura, '04_atraso_conocido.png')
    numeros.append('- % demorados por atraso conocido del avión: ' + ', '.join(
        f"{t}: {p:.0f}%" for t, p in zip(por_atraso['tramo'], por_atraso['pct_demorados'])))


def figura_causas_de_demora(numeros: list[str]) -> None:
    principales = pl.read_csv(RUTA_AEROPUERTOS_PRINCIPALES)['Origin'].to_list()
    minutos = (
        pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet').filter(pl.col('Origin').is_in(principales))
        .select([pl.col(c).sum() for c in CAUSAS_DEMORA]).collect()
    )
    total = sum(minutos.row(0))
    participaciones = sorted(
        ((CAUSAS_DEMORA[c], 100 * minutos[c][0] / total) for c in CAUSAS_DEMORA), key=lambda par: par[1],
    )
    figura, eje = plt.subplots(figsize=(10, 3.6))
    nombres = [nombre for nombre, _ in participaciones]
    valores = [valor for _, valor in participaciones]
    colores = [COLOR_DEMORA if nombre == 'Avión que llega tarde' else COLOR_NEUTRO for nombre in nombres]
    eje.barh(nombres, valores, color=colores, height=0.6)
    for posicion, valor in enumerate(valores):
        eje.text(valor, posicion, f' {valor:.1f}%', va='center', color=TEXTO_PRIMARIO, fontsize=10)
    eje.set_title('Minutos de demora por causa (BTS): la mayor parte se hereda del vuelo anterior', loc='left')
    eje.grid(axis='y', visible=False)
    guardar(figura, '05_causas_demora.png')
    numeros.append('- Minutos de demora por causa: ' + ', '.join(f'{n} {v:.1f}%' for n, v in reversed(participaciones)) + '.')


def figura_clima(numeros: list[str]) -> None:
    condiciones = {
        'Tormenta en origen': pl.col('origen_clima_tormenta'),
        'Nieve en origen': pl.col('origen_clima_nieve'),
        'Visibilidad < 3 mi': pl.col('origen_clima_vsby') < 3,
        'Techo < 1.000 pies': pl.col('origen_clima_techo_pies') < 1000,
    }
    filas = []
    datos = vuelos_con_features()
    for nombre, condicion in condiciones.items():
        resultado = datos.filter(pl.col('origen_clima_vsby').is_not_null()).group_by(condicion.fill_null(False).alias('si')).agg(tasas(None)).collect()
        for fila in resultado.iter_rows(named=True):
            filas.append({'condicion': nombre, **fila})
    tabla = pl.DataFrame(filas)
    figura, (izquierda, derecha) = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    nombres = list(condiciones)
    for eje, columna, color, titulo in (
        (izquierda, 'pct_demorados', COLOR_DEMORA, '% demorados'),
        (derecha, 'pct_cancelados', COLOR_CANCELACION, '% cancelados'),
    ):
        con = [tabla.filter((pl.col('condicion') == n) & pl.col('si'))[columna][0] for n in nombres]
        sin = [tabla.filter((pl.col('condicion') == n) & ~pl.col('si'))[columna][0] for n in nombres]
        posiciones = list(range(len(nombres)))
        eje.barh([p + 0.2 for p in posiciones], sin, height=0.38, color=COLOR_NEUTRO, label='Sin la condición')
        eje.barh([p - 0.2 for p in posiciones], con, height=0.38, color=color, label='Con la condición')
        eje.set_yticks(posiciones, nombres)
        eje.set_title(titulo, loc='left')
        eje.legend(frameon=False, loc='lower right')
        eje.grid(axis='y', visible=False)
    figura.suptitle('Clima en el aeropuerto de origen, último METAR antes del corte', x=0.01, ha='left',
                    fontsize=14, fontweight='bold', color=TEXTO_PRIMARIO)
    figura.tight_layout()
    guardar(figura, '06_clima.png')
    for fila in tabla.filter(pl.col('si')).iter_rows(named=True):
        numeros.append(f"- {fila['condicion']}: {fila['vuelos']:,} vuelos, {fila['pct_demorados']:.1f}% demorados, {fila['pct_cancelados']:.2f}% cancelados.")


def figura_cancelaciones_concentradas(numeros: list[str]) -> None:
    diario = (
        vuelos_con_features().group_by('FlightDate')
        .agg(pl.len().alias('vuelos'), pl.col('objetivo_cancelado').sum().alias('cancelados'))
        .sort('cancelados', descending=True).collect()
    )
    total = diario['cancelados'].sum()
    acumulado = (diario['cancelados'].cum_sum() / total * 100).to_list()
    dias = list(range(1, diario.height + 1))
    porcentaje_dias = [100 * d / diario.height for d in dias]
    figura, eje = plt.subplots(figsize=(10, 4.2))
    eje.plot(porcentaje_dias, acumulado, color=COLOR_CANCELACION, linewidth=2)
    cinco = acumulado[int(diario.height * 0.05) - 1]
    eje.annotate(f'El 5% de los días concentra el {cinco:.0f}% de las cancelaciones', (5, cinco),
                 xytext=(20, -25), textcoords='offset points', color=TEXTO_PRIMARIO, fontsize=10,
                 arrowprops={'arrowstyle': '-', 'color': TEXTO_SECUNDARIO})
    eje.set_xlabel('% de los días, del peor al mejor')
    eje.set_ylabel('% acumulado de cancelaciones')
    eje.set_title('Las cancelaciones se concentran en pocos días', loc='left')
    guardar(figura, '07_cancelaciones_concentradas.png')
    peores = diario.head(5).with_columns((pl.col('cancelados') / pl.col('vuelos') * 100).alias('pct'))
    numeros.append(f'- El 5% de los días concentra el {cinco:.0f}% de las cancelaciones.')
    numeros.append('- Peores días: ' + ', '.join(f"{f} ({p:.0f}%)" for f, p in zip(peores['FlightDate'], peores['pct'])) + '.')


def figura_aeropuertos(numeros: list[str]) -> None:
    por_aeropuerto = vuelos_con_features().group_by('Origin').agg(tasas(None)).sort('pct_demorados').collect()
    figura, eje = plt.subplots(figsize=(8, 8))
    eje.barh(por_aeropuerto['Origin'], por_aeropuerto['pct_demorados'], color=COLOR_DEMORA, height=0.7)
    eje.set_title('% demorados por aeropuerto de origen', loc='left')
    eje.grid(axis='y', visible=False)
    guardar(figura, '08_aeropuertos.png')
    mejor = por_aeropuerto.row(0, named=True)
    peor = por_aeropuerto.row(-1, named=True)
    numeros.append(f"- Aeropuerto con menos demora: {mejor['Origin']} ({mejor['pct_demorados']:.1f}%); con más: {peor['Origin']} ({peor['pct_demorados']:.1f}%).")


def figura_congestion(numeros: list[str]) -> None:
    tramos = [-1, 0, 2, 5, 10, 20]
    etiquetas = ['≤ −1', '0', '1–2', '3–5', '6–10', '11–20', '> 20']
    por_pendientes = (
        vuelos_con_features().with_columns(pl.col('origen_pendientes_2h').cut(tramos, labels=etiquetas).cast(pl.Utf8).alias('tramo'))
        .group_by('tramo').agg(tasas(None)).collect()
    )
    orden = {etiqueta: indice for indice, etiqueta in enumerate(etiquetas)}
    por_pendientes = por_pendientes.with_columns(pl.col('tramo').replace_strict(orden).alias('orden')).sort('orden')
    figura, eje = plt.subplots(figsize=(10, 4.2))
    eje.bar(por_pendientes['tramo'], por_pendientes['pct_demorados'], color=COLOR_DEMORA, width=0.7, edgecolor='white', linewidth=2)
    eje.set_title('Vuelos que debían salir del origen en las últimas 2 h y no salieron', loc='left')
    eje.set_xlabel('Vuelos pendientes en el origen (programados − salidos, ventana de 2 h)')
    eje.set_ylabel('% demorados')
    guardar(figura, '09_congestion.png')
    numeros.append('- % demorados por pendientes en origen: ' + ', '.join(
        f"{t}: {p:.0f}%" for t, p in zip(por_pendientes['tramo'], por_pendientes['pct_demorados'])))


def figura_avisos(numeros: list[str]) -> None:
    columnas = vuelos_con_features().collect_schema().names()
    if 'origen_avisos_ground_stop_6h' not in columnas:
        numeros.append('- Avisos FAA: todavía no están en las features.')
        return
    hay_aviso = ((pl.col('origen_avisos_ground_stop_6h') + pl.col('origen_avisos_gdp_6h')
                  + pl.col('destino_avisos_ground_stop_6h') + pl.col('destino_avisos_gdp_6h')) > 0).alias('hay_aviso')
    tabla = vuelos_con_features().group_by(hay_aviso).agg(tasas(None)).sort('hay_aviso').collect()
    figura, (izquierda, derecha) = plt.subplots(1, 2, figsize=(11, 3.4), sharey=True)
    etiquetas = ['Sin aviso', 'Con aviso GS/GDP']
    izquierda.barh(etiquetas, tabla['pct_demorados'], color=[COLOR_NEUTRO, COLOR_DEMORA], height=0.6)
    izquierda.set_title('% demorados', loc='left')
    derecha.barh(etiquetas, tabla['pct_cancelados'], color=[COLOR_NEUTRO, COLOR_CANCELACION], height=0.6)
    derecha.set_title('% cancelados', loc='left')
    for eje, columna in ((izquierda, 'pct_demorados'), (derecha, 'pct_cancelados')):
        for posicion, valor in enumerate(tabla[columna]):
            eje.text(valor, posicion, f' {valor:.1f}%', va='center', color=TEXTO_PRIMARIO, fontsize=10)
        eje.grid(axis='y', visible=False)
    figura.suptitle('Avisos de Ground Stop / Ground Delay Program de la FAA en origen o destino (6 h antes del corte)',
                    x=0.01, ha='left', fontsize=13, fontweight='bold', color=TEXTO_PRIMARIO)
    figura.tight_layout()
    guardar(figura, '10_avisos_faa.png')
    for fila in tabla.iter_rows(named=True):
        numeros.append(f"- Aviso GS/GDP = {fila['hay_aviso']}: {fila['vuelos']:,} vuelos, {fila['pct_demorados']:.1f}% demorados, {fila['pct_cancelados']:.2f}% cancelados.")


def main() -> None:
    DIR_FIGURAS.mkdir(parents=True, exist_ok=True)
    configurar_estilo()
    numeros = ['# EDA — cifras clave (vuelos desde los 30 aeropuertos, 2022-01 a 2026-05, sin cadenas del avión inconsistentes)', '']
    for figura in (
        figura_tasas_por_mes, figura_demora_por_hora, figura_estado_del_avion, figura_atraso_conocido,
        figura_causas_de_demora, figura_clima, figura_cancelaciones_concentradas, figura_aeropuertos,
        figura_congestion, figura_avisos,
    ):
        figura(numeros)
        print(f'{figura.__name__}: listo', flush=True)
    RUTA_NUMEROS.write_text('\n'.join(numeros) + '\n', encoding='utf-8')
    print('\n'.join(numeros))


if __name__ == '__main__':
    main()
