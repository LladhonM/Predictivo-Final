"""Features de cada vuelo con la información disponible 2 horas antes de su salida programada (el corte).

Regla del proyecto (spec §4.1): una feature solo usa eventos ocurridos antes del corte.
La marca de cancelado de otros vuelos NO se usa: el BTS no dice cuándo se decidió la cancelación,
así que un vuelo demorado que se canceló después del corte filtraría información futura.
"""
from datetime import timedelta

import holidays
import polars as pl

HORAS_DE_ANTICIPACION = 2
VENTANA_CONGESTION = '2h'
VENTANA_AEROLINEA = '3h'
MAXIMA_SEPARACION_TRAMOS = timedelta(hours=24)
TOLERANCIA_METAR = '3h'
DEMORA_PUBLICACION_METAR_MIN = 5
# Salir más de 1 hora antes de lo programado es un error de datos (y podría meter al propio vuelo en su ventana).
ADELANTO_MAXIMO_MIN = -60
# Sin capas BKN/OVC/VV no hay techo: se usa un valor alto en pies.
TECHO_SIN_NUBES = 30000.0
FENOMENOS_METAR = {'tormenta': 'TS', 'nieve': 'SN', 'congelante': 'FZ', 'lluvia': 'RA', 'niebla': 'FG'}
CAPAS_QUE_FORMAN_TECHO = ['BKN', 'OVC', 'VV']


def minutos_desde_medianoche(columna: str) -> pl.Expr:
    """hhmm a minutos; 2400 es la medianoche del día siguiente (1440)."""
    return (pl.col(columna).cast(pl.Int32) // 100) * 60 + pl.col(columna).cast(pl.Int32) % 100


def local_a_utc(vuelos: pl.DataFrame, columna_local: str, columna_zona: str, columna_salida: str) -> pl.DataFrame:
    """Polars convierte con una sola zona por operación, así que se procesa zona por zona."""
    partes = []
    for zona in vuelos[columna_zona].drop_nulls().unique().to_list():
        parte = vuelos.filter(pl.col(columna_zona) == zona).with_columns(
            pl.col(columna_local)
            .dt.replace_time_zone(zona, ambiguous='earliest', non_existent='null')
            .dt.convert_time_zone('UTC')
            .alias(columna_salida)
        )
        partes.append(parte)
    return pl.concat(partes)


def preparar_vuelos(vuelos: pl.DataFrame, aeropuertos: pl.DataFrame) -> pl.DataFrame:
    """Agrega horarios programados y reales en UTC, el corte y un id por vuelo."""
    zonas = aeropuertos.select(pl.col('codigo_bts').alias('Origin'), pl.col('tzname').alias('zona_origen'))
    salida_local = pl.col('FlightDate').cast(pl.Datetime('us')) + pl.duration(minutes=minutos_desde_medianoche('CRSDepTime'))
    con_local = vuelos.join(zonas, on='Origin', how='left').with_columns(salida_local.alias('salida_prog_local'))
    con_utc = local_a_utc(con_local, 'salida_prog_local', 'zona_origen', 'salida_prog_utc')

    duracion_programada = pl.duration(minutes=pl.col('CRSElapsedTime').cast(pl.Int64))
    demora_salida = pl.duration(minutes=pl.col('DepDelay').cast(pl.Int64))
    demora_llegada = pl.duration(minutes=pl.col('ArrDelay').cast(pl.Int64))
    return (
        con_utc.with_columns(
            (pl.col('salida_prog_utc') + duracion_programada).alias('llegada_prog_utc'),
            # Sin mirar Cancelled: un vuelo que salió del gate y después se canceló igual salió (auditoría Gemini).
            (pl.col('salida_prog_utc') + demora_salida).alias('salida_real_utc'),
            (pl.col('salida_prog_utc') + duracion_programada + demora_llegada).alias('llegada_real_utc'),
            (pl.col('salida_prog_utc') - pl.duration(hours=HORAS_DE_ANTICIPACION)).alias('corte_utc'),
        )
        .sort('salida_prog_utc')
        .with_row_index('id_vuelo')
    )


def features_avion_que_llega(vuelos: pl.DataFrame) -> pl.DataFrame:
    """Estado, en el corte, del tramo anterior del mismo avión (por matrícula)."""
    columnas_previas = [
        'Dest', 'salida_prog_utc', 'llegada_prog_utc', 'salida_real_utc', 'llegada_real_utc', 'DepDelay', 'ArrDelay',
    ]
    cadena = vuelos.filter(pl.col('Tail_Number').is_not_null()).sort(['Tail_Number', 'salida_prog_utc'])
    cadena = cadena.with_columns([pl.col(c).shift(1).over('Tail_Number').alias(f'prev_{c}') for c in columnas_previas])

    corte = pl.col('corte_utc')
    separacion = pl.col('salida_prog_utc') - pl.col('prev_salida_prog_utc')
    hay_previo = (pl.col('prev_salida_prog_utc').is_not_null() & (separacion <= MAXIMA_SEPARACION_TRAMOS)).fill_null(False)
    aterrizo = (hay_previo & (pl.col('prev_llegada_real_utc') < corte)).fill_null(False)
    salio = (hay_previo & (pl.col('prev_salida_real_utc') < corte)).fill_null(False)
    debia_salir = (hay_previo & (pl.col('prev_salida_prog_utc') < corte)).fill_null(False)
    minutos_sin_salir = (corte - pl.col('prev_salida_prog_utc')).dt.total_minutes()

    estado = (
        pl.when(~hay_previo).then(pl.lit('sin_previo'))
        .when(aterrizo).then(pl.lit('aterrizo'))
        .when(salio).then(pl.lit('en_vuelo'))
        .when(debia_salir).then(pl.lit('demorado_en_tierra'))
        .otherwise(pl.lit('por_salir'))
    )
    # Mejor dato de atraso del avión que se conoce en el corte (cota inferior si todavía no salió).
    atraso_conocido = (
        pl.when(~hay_previo).then(None)
        .when(aterrizo).then(pl.col('prev_ArrDelay'))
        .when(salio).then(pl.col('prev_DepDelay'))
        .when(debia_salir).then(minutos_sin_salir.cast(pl.Float32))
        .otherwise(0.0)
    )
    margen_programado = (pl.col('salida_prog_utc') - pl.col('prev_llegada_prog_utc')).dt.total_minutes()

    return cadena.with_columns(
        estado.alias('previo_estado'),
        atraso_conocido.cast(pl.Float32).alias('previo_atraso_conocido'),
        pl.when(hay_previo).then(margen_programado).cast(pl.Float32).alias('previo_margen_programado'),
        pl.col('salida_prog_utc').rank('ordinal').over(['Tail_Number', 'FlightDate']).cast(pl.Int16).alias('tramo_del_dia'),
        pl.len().over(['Tail_Number', 'FlightDate']).cast(pl.Int16).alias('tramos_del_dia'),
        pl.when(hay_previo).then(pl.col('prev_Dest') == pl.col('Origin')).alias('previo_conecta'),
    ).with_columns(
        # Inconsistente: el tramo previo no termina en nuestro origen o llega después de nuestra salida.
        # Solo pasa por cambios de avión o cancelaciones, que el BTS registra después de ocurridos.
        (pl.col('previo_conecta').not_() | (pl.col('previo_margen_programado') < 0)).fill_null(False).alias('cadena_inconsistente'),
    ).with_columns(
        (pl.col('previo_margen_programado') - pl.col('previo_atraso_conocido')).alias('previo_holgura_restante'),
    ).select(
        'id_vuelo', 'previo_estado', 'previo_atraso_conocido', 'previo_margen_programado',
        'previo_holgura_restante', 'tramo_del_dia', 'tramos_del_dia', 'previo_conecta', 'cadena_inconsistente',
    )


def estadisticas_moviles(
    eventos: pl.DataFrame, columna_grupo: str, columna_tiempo: str, periodo: str, agregaciones: list[pl.Expr]
) -> pl.DataFrame:
    """Para cada evento, agregados de los eventos del mismo grupo en (tiempo − periodo, tiempo]."""
    ordenados = eventos.sort([columna_grupo, columna_tiempo])
    moviles = ordenados.rolling(index_column=columna_tiempo, period=periodo, group_by=columna_grupo).agg(agregaciones)
    # Con horarios repetidos, la última fila del instante ya incluye a todas.
    return moviles.unique(subset=[columna_grupo, columna_tiempo], keep='last').sort(columna_tiempo)


def unir_en_el_corte(
    objetivo: pl.DataFrame, estadisticas: pl.DataFrame, clave_objetivo: str, clave_estadisticas: str,
    columna_tiempo: str, tolerancia: str, prefijo: str,
) -> pl.DataFrame:
    """Une a cada vuelo las últimas estadísticas calculadas en o antes de su corte."""
    columnas = [c for c in estadisticas.columns if c not in (clave_estadisticas, columna_tiempo)]
    # Un instante antes del corte: un evento exactamente en el corte no se usa.
    izquierda = objetivo.select(
        'id_vuelo', pl.col(clave_objetivo).alias('_clave'),
        (pl.col('corte_utc') - pl.duration(microseconds=1)).alias('corte_utc'),
    ).sort('corte_utc')
    derecha = estadisticas.rename({clave_estadisticas: '_clave', columna_tiempo: '_momento'})
    unido = izquierda.join_asof(
        derecha, left_on='corte_utc', right_on='_momento', by='_clave', strategy='backward', tolerance=tolerancia, check_sortedness=False,
    )
    return unido.select('id_vuelo', *[pl.col(c).alias(f'{prefijo}{c}') for c in columnas])


def features_congestion(vuelos: pl.DataFrame, objetivo: pl.DataFrame, columna_aeropuerto: str, prefijo: str) -> pl.DataFrame:
    """Salidas reales y programadas de las últimas 2 horas en un aeropuerto, vistas en el corte."""
    salidas = vuelos.filter(pl.col('salida_real_utc').is_not_null() & (pl.col('DepDelay') >= ADELANTO_MAXIMO_MIN)).select(
        pl.col('Origin').alias('aeropuerto'), 'salida_real_utc', 'DepDelay',
    )
    stats_salidas = estadisticas_moviles(salidas, 'aeropuerto', 'salida_real_utc', VENTANA_CONGESTION, [
        pl.len().alias('salidas_2h'),
        pl.col('DepDelay').mean().alias('demora_media_2h'),
        (pl.col('DepDelay') >= 15).mean().alias('pct_demora15_2h'),
    ])
    programadas = vuelos.select(pl.col('Origin').alias('aeropuerto'), 'salida_prog_utc')
    stats_programadas = estadisticas_moviles(programadas, 'aeropuerto', 'salida_prog_utc', VENTANA_CONGESTION, [
        pl.len().alias('programadas_2h'),
    ])
    con_salidas = unir_en_el_corte(objetivo, stats_salidas, columna_aeropuerto, 'aeropuerto', 'salida_real_utc', VENTANA_CONGESTION, prefijo)
    con_programadas = unir_en_el_corte(objetivo, stats_programadas, columna_aeropuerto, 'aeropuerto', 'salida_prog_utc', VENTANA_CONGESTION, prefijo)
    unido = con_salidas.join(con_programadas, on='id_vuelo', how='left')
    conteos = [f'{prefijo}salidas_2h', f'{prefijo}programadas_2h']
    return unido.with_columns([pl.col(c).fill_null(0) for c in conteos]).with_columns(
        # Atraso acumulado: vuelos que debían salir en la ventana y todavía no salieron (aprox.).
        (pl.col(f'{prefijo}programadas_2h').cast(pl.Int32) - pl.col(f'{prefijo}salidas_2h').cast(pl.Int32)).alias(f'{prefijo}pendientes_2h'),
    )


def features_aerolinea(vuelos: pl.DataFrame, objetivo: pl.DataFrame) -> pl.DataFrame:
    """Demora de toda la red de la aerolínea en las últimas 3 horas, vista en el corte."""
    salidas = vuelos.filter(pl.col('salida_real_utc').is_not_null() & (pl.col('DepDelay') >= ADELANTO_MAXIMO_MIN)).select('Reporting_Airline', 'salida_real_utc', 'DepDelay')
    stats = estadisticas_moviles(salidas, 'Reporting_Airline', 'salida_real_utc', VENTANA_AEROLINEA, [
        pl.len().alias('salidas_3h'),
        pl.col('DepDelay').mean().alias('demora_media_3h'),
        (pl.col('DepDelay') >= 15).mean().alias('pct_demora15_3h'),
    ])
    return unir_en_el_corte(objetivo, stats, 'Reporting_Airline', 'Reporting_Airline', 'salida_real_utc', VENTANA_AEROLINEA, 'aerolinea_')


def derivar_clima(clima: pl.DataFrame) -> pl.DataFrame:
    capas_con_techo = []
    for capa in (1, 2, 3):
        forma_techo = pl.col(f'skyc{capa}').is_in(CAPAS_QUE_FORMAN_TECHO)
        capas_con_techo.append(pl.when(forma_techo).then(pl.col(f'skyl{capa}')))
    techo = pl.min_horizontal(capas_con_techo).fill_null(TECHO_SIN_NUBES)
    fenomenos = [pl.col('wxcodes').str.contains(codigo).fill_null(False).alias(nombre) for nombre, codigo in FENOMENOS_METAR.items()]
    return clima.select(
        'estacion', 'momento_utc', 'tmpf', 'sknt', 'vsby', 'p01i',
        pl.col('gust').fill_null(0.0).alias('rafaga'),
        techo.alias('techo_pies'),
        *fenomenos,
    )


def features_clima(objetivo: pl.DataFrame, clima_derivado: pl.DataFrame, aeropuertos: pl.DataFrame, columna_aeropuerto: str, prefijo: str) -> pl.DataFrame:
    """Último METAR publicado en o antes del corte, en el aeropuerto indicado."""
    estaciones = aeropuertos.select(pl.col('codigo_bts').alias(columna_aeropuerto), 'estacion_iem')
    # El METAR se publica unos minutos después de la observación: se exige que esté observado 5 min antes del corte.
    izquierda = objetivo.select(
        'id_vuelo', columna_aeropuerto,
        (pl.col('corte_utc') - pl.duration(minutes=DEMORA_PUBLICACION_METAR_MIN)).alias('corte_utc'),
    ).join(estaciones, on=columna_aeropuerto, how='left').sort('corte_utc')
    unido = izquierda.join_asof(
        clima_derivado.sort('momento_utc'), left_on='corte_utc', right_on='momento_utc',
        by_left='estacion_iem', by_right='estacion', strategy='backward', tolerance=TOLERANCIA_METAR,
        check_sortedness=False,
    )
    variables = [c for c in clima_derivado.columns if c not in ('estacion', 'momento_utc')]
    return unido.select('id_vuelo', *[pl.col(c).alias(f'{prefijo}{c}') for c in variables])


def tabla_de_feriados(primer_anio: int, ultimo_anio: int) -> pl.DataFrame:
    fechas = sorted(holidays.US(years=range(primer_anio, ultimo_anio + 1)).keys())
    return pl.DataFrame({'feriado': fechas}).with_columns(pl.col('feriado').cast(pl.Date))


def features_programacion(objetivo: pl.DataFrame, vuelos: pl.DataFrame) -> pl.DataFrame:
    """Lo que se sabe por el itinerario: hora, calendario, ruta y demanda programada del aeropuerto."""
    anios = objetivo['FlightDate'].dt.year()
    feriados = tabla_de_feriados(anios.min() - 1, anios.max() + 1)
    fechas = objetivo.select('id_vuelo', 'FlightDate').sort('FlightDate')
    anterior = fechas.join_asof(feriados.rename({'feriado': 'feriado_anterior'}), left_on='FlightDate', right_on='feriado_anterior', strategy='backward')
    posterior = anterior.join_asof(feriados.rename({'feriado': 'feriado_posterior'}), left_on='FlightDate', right_on='feriado_posterior', strategy='forward')
    dias_al_feriado = posterior.select(
        'id_vuelo',
        pl.min_horizontal(
            (pl.col('FlightDate') - pl.col('feriado_anterior')).dt.total_days(),
            (pl.col('feriado_posterior') - pl.col('FlightDate')).dt.total_days(),
        ).cast(pl.Int16).alias('dias_al_feriado'),
    )

    hora_local = (pl.col('CRSDepTime').cast(pl.Int32) // 100).alias('hora_local')
    demanda_hora = vuelos.group_by('Origin', 'FlightDate', hora_local).agg(pl.len().alias('programadas_misma_hora_origen'))
    base = objetivo.select(
        'id_vuelo', 'Origin', 'FlightDate', hora_local,
        minutos_desde_medianoche('CRSDepTime').alias('minuto_del_dia'),
        pl.col('FlightDate').dt.weekday().alias('dia_semana'),
        pl.col('FlightDate').dt.month().alias('mes'),
        pl.col('FlightDate').dt.ordinal_day().alias('dia_del_anio'),
        pl.col('Distance').alias('distancia'),
        pl.col('CRSElapsedTime').alias('duracion_programada'),
    )
    return (
        base.join(demanda_hora, on=['Origin', 'FlightDate', 'hora_local'], how='left')
        .join(dias_al_feriado, on='id_vuelo', how='left')
        .drop('Origin', 'FlightDate')
    )


def features_avion_faa(objetivo: pl.DataFrame, aviones: pl.DataFrame, modelos_frecuentes: list[str]) -> pl.DataFrame:
    """Edad, asientos y modelo. No se usa la marca de baja del registro: la baja puede ser posterior al vuelo."""
    unido = objetivo.select('id_vuelo', 'Tail_Number', 'FlightDate').join(
        aviones.select('matricula', 'anio_fabricacion', 'asientos', 'modelo'),
        left_on='Tail_Number', right_on='matricula', how='left',
    )
    edad = pl.col('FlightDate').dt.year() - pl.col('anio_fabricacion')
    return unido.select(
        'id_vuelo',
        pl.when(edad.is_between(0, 60)).then(edad).cast(pl.Int16).alias('avion_edad'),
        'asientos',
        pl.when(pl.col('modelo').is_in(modelos_frecuentes)).then(pl.col('modelo')).otherwise(pl.lit('OTRO')).alias('avion_modelo'),
    )


VENTANA_AVISOS = '6h'


def clasificar_avisos(avisos: pl.DataFrame) -> pl.DataFrame:
    """Marca cada aviso de la FAA como Ground Stop, Ground Delay Program o cancelación de alguno de ellos."""
    titulo = pl.col('titulo').str.to_uppercase()
    es_cancelacion = titulo.str.contains('CNX') | titulo.str.contains('CANCEL')
    es_ground_stop = (titulo.str.contains('GROUND STOP') | titulo.str.contains(' GS')) & ~es_cancelacion
    es_gdp = (titulo.str.contains('GROUND DELAY') | titulo.str.contains('GDP')) & ~es_cancelacion
    return avisos.select(
        'aeropuerto', 'envio_utc',
        es_ground_stop.alias('es_ground_stop'), es_gdp.alias('es_gdp'), es_cancelacion.alias('es_cancelacion'),
    )


def features_avisos_faa(objetivo: pl.DataFrame, avisos_clasificados: pl.DataFrame, columna_aeropuerto: str, prefijo: str) -> pl.DataFrame:
    """Avisos de GS/GDP enviados para el aeropuerto en las 6 horas previas al corte (la hora de envío es pública)."""
    stats = estadisticas_moviles(avisos_clasificados, 'aeropuerto', 'envio_utc', VENTANA_AVISOS, [
        pl.col('es_ground_stop').sum().alias('avisos_ground_stop_6h'),
        pl.col('es_gdp').sum().alias('avisos_gdp_6h'),
        pl.col('es_cancelacion').sum().alias('avisos_cancelacion_6h'),
    ])
    unido = unir_en_el_corte(objetivo, stats, columna_aeropuerto, 'aeropuerto', 'envio_utc', VENTANA_AVISOS, prefijo)
    columnas = [c for c in unido.columns if c != 'id_vuelo']
    return unido.with_columns([pl.col(c).fill_null(0).cast(pl.Int16) for c in columnas])
