"""Genera todas las imágenes de complemento de la presentación (tablero, tiras de sección, tablas y diagramas).

Los textos de las diapositivas quedan editables en Canva; acá solo se dibuja lo que necesita la tipografía del tablero.
Uso: .venv/bin/python presentacion/piezas.py
"""
from pathlib import Path

import polars as pl
from PIL import Image, ImageDraw

from tablero import (
    AMBAR, CREMA, DIR_SALIDA, GRIS, ROJO, VERDE, COLOR_ESTADO,
    ancho_fila, dibujar_fila, fuente_rotulo, fuente_texto, lienzo_tablero, portada, px, texto, tira_de_seccion,
)

RAIZ = Path(__file__).resolve().parents[1]
RUTA_EXPERIMENTOS = RAIZ / 'reports' / 'experimentos.csv'
FONDO_PANEL = (27, 29, 33)
GRAFITO = (27, 29, 33)
CREMA_OSCURA = (226, 218, 200)
TRANSPARENTE = (0, 0, 0, 0)

# Código, sección y estado de la tira de cada diapositiva de contenido (guion.md).
TIRAS = {
    'AP101': ('PROBLEMA', 'DEMORADO'), 'AP102': ('PROBLEMA', 'CANCELADO'), 'AP103': ('PROBLEMA', 'DEMORADO'),
    'AP104': ('NEGOCIO', 'A TIEMPO'), 'AP105': ('PRODUCCION', 'A TIEMPO'),
    'AP106': ('DATOS', 'A TIEMPO'), 'AP107': ('DATOS', 'A TIEMPO'), 'AP108': ('DATOS', 'A TIEMPO'),
    'AP109': ('EDA', 'DEMORADO'), 'AP110': ('EDA', 'DEMORADO'), 'AP111': ('EDA', 'DEMORADO'), 'AP112': ('EDA', 'DEMORADO'),
    'AP113': ('EDA', 'DEMORADO'), 'AP114': ('EDA', 'CANCELADO'), 'AP115': ('EDA', 'DEMORADO'), 'AP116': ('EDA', 'CANCELADO'),
    'AP118': ('MODELO', 'EMBARCANDO'), 'AP119': ('MODELO', 'EMBARCANDO'), 'AP120': ('MODELO', 'EMBARCANDO'),
    'AP121': ('MODELO', 'EMBARCANDO'), 'AP122': ('LEAKAGE', 'CANCELADO'), 'AP123': ('LEAKAGE', 'CANCELADO'),
    'AP124': ('LEAKAGE', 'CANCELADO'), 'AP125': ('MODELO', 'EMBARCANDO'), 'AP126': ('MODELO', 'EMBARCANDO'),
    'AP127': ('MODELO', 'EMBARCANDO'), 'AP128': ('MODELO', 'EMBARCANDO'), 'AP129': ('MODELO', 'A TIEMPO'),
    'AP130': ('PRUEBA', 'A TIEMPO'), 'AP131': ('PRUEBA', 'A TIEMPO'), 'AP132': ('PRUEBA', 'A TIEMPO'),
    'AP133': ('PRUEBA', 'A TIEMPO'), 'AP134': ('PRUEBA', 'A TIEMPO'), 'AP135': ('UA1812', 'DEMORADO'),
    'AP136': ('LIMITES', 'DEMORADO'), 'A1': ('ANEXO', 'FEATURES'), 'A2': ('ANEXO', 'EXPERIMENTOS'),
    'A3': ('ANEXO', 'METRICAS'), 'A4': ('ANEXO', 'AUDITORIA'), 'A5': ('ANEXO', 'REPRODUCIR'), 'A6': ('ANEXO', 'AEROPUERTOS'),
}


def lienzo_transparente(ancho: float, alto: float) -> Image.Image:
    return Image.new('RGBA', (px(ancho), px(alto)), TRANSPARENTE)


def panel(ancho: float, alto: float) -> Image.Image:
    """Panel oscuro de esquinas redondeadas, para montar un tablero sobre una tarjeta crema."""
    lienzo = lienzo_transparente(ancho, alto)
    fondo = lienzo_tablero(px(ancho), px(alto)).convert('RGBA')
    mascara = Image.new('L', lienzo.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, lienzo.width - 1, lienzo.height - 1), radius=px(22), fill=255)
    lienzo.paste(fondo, (0, 0), mascara)
    return lienzo


def coma(valor: float, decimales: int) -> str:
    return f'{valor:.{decimales}f}'.replace('.', ',')


def guardar(imagen: Image.Image, nombre: str) -> None:
    imagen.save(DIR_SALIDA / f'{nombre}.png')


# ---------------------------------------------------------------------------------------------------------------
# Golpes, separadores y diagramas sobre fondo oscuro (transparentes)
# ---------------------------------------------------------------------------------------------------------------
def fila_grande(contenido: str, alto: float, color: tuple = AMBAR) -> Image.Image:
    lienzo = Image.new('RGBA', (ancho_fila(contenido, px(alto)), px(alto)), TRANSPARENTE)
    dibujar_fila(lienzo, 0, 0, contenido, px(alto), color)
    return lienzo


def separador(codigo: str, seccion: str, estado: str) -> Image.Image:
    """Tablero grande de los separadores: código y estado chicos, la sección enorme."""
    lienzo = lienzo_transparente(1680, 500)
    dibujar_fila(lienzo, 0, 0, codigo, px(80))
    x_estado = lienzo.width - ancho_fila(estado, px(80))
    dibujar_fila(lienzo, x_estado, 0, estado, px(80), COLOR_ESTADO.get(estado, AMBAR))
    dibujar_fila(lienzo, 0, px(150), seccion, px(340))
    return lienzo


def linea_de_tiempo_regla() -> Image.Image:
    """La regla de las 2 horas: corte a las 11:35, salida a las 13:35."""
    lienzo = lienzo_transparente(1680, 330)
    dibujo = ImageDraw.Draw(lienzo)
    alto = px(96)
    y_linea = px(250)
    dibujo.line((0, y_linea, px(560), y_linea), fill=AMBAR, width=px(6))
    dibujo.line((px(560), y_linea, lienzo.width, y_linea), fill=(80, 84, 92), width=px(6))
    for x_centro, hora, rotulo, color in ((560, '11:35', 'CORTE', AMBAR), (1500, '13:35', 'SALIDA', CREMA)):
        x = px(x_centro) - ancho_fila(hora, alto) // 2
        dibujar_fila(lienzo, x, px(40), hora, alto)
        dibujo.ellipse((px(x_centro - 16), y_linea - px(16), px(x_centro + 16), y_linea + px(16)), fill=color)
        texto(lienzo, x_centro, 0, rotulo, fuente_rotulo(26), color, 'ma')
    texto(lienzo, 280, 280, 'LO QUE USA EL MODELO', fuente_rotulo(24), AMBAR, 'ma')
    texto(lienzo, 1030, 280, 'NO SE PUEDE SABER', fuente_rotulo(24), GRIS, 'ma')
    return lienzo


# ---------------------------------------------------------------------------------------------------------------
# Tableros con tablas (paneles oscuros con esquinas redondeadas)
# ---------------------------------------------------------------------------------------------------------------
def tablero_tabla(encabezados: list[tuple[str, float]], filas: list[list], ancho: float, alto_fila: float = 54,
                  titulo: str | None = None) -> Image.Image:
    """Panel con columnas: encabezados = [(nombre, x)], filas = [[(texto, color, es_paleta), ...]]."""
    margen_arriba = 92 if titulo else 40
    alto_total = margen_arriba + 56 + len(filas) * (alto_fila + 22) + 24
    lienzo = panel(ancho, alto_total)
    dibujo = ImageDraw.Draw(lienzo)
    if titulo:
        texto(lienzo, 44, 34, titulo, fuente_rotulo(26), AMBAR)
    for nombre, x in encabezados:
        texto(lienzo, x, margen_arriba, nombre, fuente_rotulo(19), GRIS)
    y_regla = margen_arriba + 36
    dibujo.line((px(44), px(y_regla), px(ancho - 44), px(y_regla)), fill=(58, 61, 68), width=px(1.5))
    y = y_regla + 18
    for fila in filas:
        for (contenido, color, es_paleta), (_, x) in zip(fila, encabezados):
            if es_paleta:
                dibujar_fila(lienzo, px(x), px(y), contenido, px(alto_fila), color)
            else:
                texto(lienzo, x, y + alto_fila / 2, contenido, fuente_rotulo(24), color, 'lm')
        y += alto_fila + 22
    return lienzo


def mejora_relativa_media(anterior: list[float], actual: list[float]) -> tuple[float, bool]:
    """Mejora media en los dos pliegues y si cumple el criterio GO (mejora en los dos y ≥ 0,1% de media)."""
    mejoras = [(a - b) / a for a, b in zip(anterior, actual)]
    media = sum(mejoras) / len(mejoras)
    return media, all(m > 0 for m in mejoras) and media >= 0.001


def perdidas_ablacion(experimentos: pl.DataFrame, letra: str, bloques: str) -> list[float]:
    filas = experimentos.filter((pl.col('experimento') == 'ablacion') & (pl.col('modelo') == letra)
                                & (pl.col('algoritmo') == 'lightgbm') & (pl.col('bloques') == bloques))
    return filas.unique(subset=['pliegue'], keep='last').sort('pliegue')['log_loss'].to_list()


def tablero_go_no_go(experimentos: pl.DataFrame) -> Image.Image:
    orden = ['historicas', 'programacion', 'avion_que_llega', 'congestion', 'clima', 'avion_faa', 'avisos_faa']
    nombres = {'programacion': 'PROGRAMACION', 'avion_que_llega': 'AVION QUE LLEGA', 'congestion': 'CONGESTION',
               'clima': 'CLIMA', 'avion_faa': 'REGISTRO FAA', 'avisos_faa': 'AVISOS FAA'}
    encabezados = [('BLOQUE', 44), ('D · MEJORA', 560), ('D', 860), ('C · MEJORA', 1130), ('C', 1430)]
    filas = []
    for cantidad in range(2, len(orden) + 1):
        fila = [(nombres[orden[cantidad - 1]], CREMA, False)]
        for letra in ('D', 'C'):
            anterior = perdidas_ablacion(experimentos, letra, '+'.join(orden[:cantidad - 1]))
            actual = perdidas_ablacion(experimentos, letra, '+'.join(orden[:cantidad]))
            media, es_go = mejora_relativa_media(anterior, actual)
            fila.append((f'{coma(100 * media, 1)}%', CREMA if es_go else ROJO, True))
            fila.append(('GO' if es_go else 'NO-GO', VERDE if es_go else ROJO, True))
        filas.append(fila)
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=50)


def tablero_algoritmos(experimentos: pl.DataFrame) -> Image.Image:
    nombres = {'logistica': 'LOGISTICA', 'lightgbm': 'LIGHTGBM', 'catboost': 'CATBOOST', 'promedio_lightgbm_catboost': 'PROMEDIO LGBM+CB'}
    algoritmos = experimentos.filter(pl.col('experimento') == 'algoritmos').unique(subset=['modelo', 'algoritmo', 'pliegue'], keep='last')
    columnas = [('D', 2024), ('D', 2025), ('C', 2024), ('C', 2025)]
    encabezados = [('ALGORITMO', 44)] + [(f'{letra} · {anio}', 560 + i * 290) for i, (letra, anio) in enumerate(columnas)]
    mejores = {}
    for letra, anio in columnas:
        del_pliegue = algoritmos.filter((pl.col('modelo') == letra) & (pl.col('pliegue') == anio))
        mejores[(letra, anio)] = del_pliegue['log_loss'].min() if del_pliegue.height else None
    filas = []
    for clave, nombre in nombres.items():
        fila = [(nombre, CREMA, False)]
        for letra, anio in columnas:
            valor = algoritmos.filter((pl.col('modelo') == letra) & (pl.col('pliegue') == anio) & (pl.col('algoritmo') == clave))['log_loss']
            if valor.is_empty():
                fila.append(('—', GRIS, False))
                continue
            decimales = 3 if letra == 'D' else 4
            color = VERDE if valor[0] == mejores[(letra, anio)] else AMBAR
            fila.append((coma(valor[0], decimales), color, True))
        filas.append(fila)
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=50)


def tablero_tabpfn(experimentos: pl.DataFrame) -> Image.Image:
    # Comparación con 500 mil vuelos de validación y los 7 bloques (experimentos T1 y T2).
    tabpfn = experimentos.filter((pl.col('experimento') == 'tabpfn') & (pl.col('n_validacion') > 400_000))
    nombres = {'tabpfn_api': 'TABPFN-4 · 500 MIL', 'lightgbm_mismo_contexto': 'LIGHTGBM · 500 MIL', 'lightgbm_muestra_completa': 'LIGHTGBM · 1,5 M'}
    columnas = [('D', 2024), ('D', 2025), ('C', 2024), ('C', 2025)]
    encabezados = [('MODELO · DATOS', 44)] + [(f'{letra} · {anio}', 620 + i * 275) for i, (letra, anio) in enumerate(columnas)]
    filas = []
    for clave, nombre in nombres.items():
        fila = [(nombre, CREMA, False)]
        for letra, anio in columnas:
            valor = tabpfn.filter((pl.col('modelo') == letra) & (pl.col('pliegue') == anio) & (pl.col('algoritmo') == clave))['log_loss'][0]
            color = VERDE if clave == 'tabpfn_api' else AMBAR
            fila.append((coma(valor, 3 if letra == 'D' else 4), color, True))
        filas.append(fila)
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=50)


def tablero_modelo_final() -> Image.Image:
    encabezados = [('MODELO', 44), ('ALGORITMO', 230)]
    filas = [
        [('C', AMBAR, True), ('TABPFN-4 + LIGHTGBM', AMBAR, True)],
        [('D', AMBAR, True), ('TABPFN-4', AMBAR, True)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1320, alto_fila=80)


def tablero_prueba() -> Image.Image:
    # Números de reports/evaluacion_prueba.md (única mirada a la prueba).
    encabezados = [('', 44), ('LOG-LOSS', 230), ('BASELINE', 640), ('MEJORA', 1060)]
    filas = [
        [('D', AMBAR, True), ('0,362', VERDE, True), ('0,492', GRIS, True), ('-26,5%', VERDE, True)],
        [('C', AMBAR, True), ('0,036', VERDE, True), ('0,066', GRIS, True), ('-45,6%', VERDE, True)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1560, alto_fila=96)


def tablero_protagonista() -> Image.Image:
    encabezados = [('HORA', 44), ('VUELO', 420), ('DESTINO', 860), ('ESTADO', 1140)]
    filas = [[('13:35', AMBAR, True), ('UA1812', AMBAR, True), ('SFO', AMBAR, True), ('DEMORADO', AMBAR, True)]]
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=72)


def tablero_estados() -> Image.Image:
    encabezados = [('ESTADO', 44), ('MODELO', 600)]
    filas = [
        [('A TIEMPO', VERDE, True), ('(1-C)·(1-D)', CREMA, False)],
        [('DEMORADO', AMBAR, True), ('(1-C)·D', CREMA, False)],
        [('CANCELADO', ROJO, True), ('C', CREMA, False)],
    ]
    return tablero_tabla(encabezados, filas, ancho=820, alto_fila=60)


def tablero_fuentes() -> Image.Image:
    encabezados = [('FUENTE', 44), ('QUE APORTA', 620), ('VOLUMEN', 1330)]
    filas = [
        [('BTS ON-TIME', AMBAR, True), ('vuelos, demoras, cancelaciones, matrícula', CREMA, False), ('30,5 M', AMBAR, True)],
        [('METAR (IEM)', AMBAR, True), ('clima hora a hora por aeropuerto', CREMA, False), ('7,6 M', AMBAR, True)],
        [('REGISTRO FAA', AMBAR, True), ('edad, modelo y asientos de cada avión', CREMA, False), ('537 MIL', AMBAR, True)],
        [('AVISOS FAA', AMBAR, True), ('Ground Stop y GDP, scrapeados', CREMA, False), ('43 MIL', AMBAR, True)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=60)


def tablero_pregunta_negocio() -> Image.Image:
    encabezados = [('MODELO', 44), ('PREGUNTA', 230)]
    filas = [
        [('C', ROJO, True), ('¿SE CANCELA?', CREMA, True)],
        [('D', AMBAR, True), ('SI SALE, ¿SALE DEMORADO?', CREMA, True)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1500, alto_fila=76)


def tablero_cadenas() -> Image.Image:
    encabezados = [('CADENAS INCONSISTENTES', 44), ('', 330)]
    filas = [
        [('3%', AMBAR, True), ('de los vuelos', CREMA, False)],
        [('40%', ROJO, True), ('de las cancelaciones', CREMA, False)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1100, alto_fila=110)


def tablero_negocio() -> Image.Image:
    """Reglas de negocio fijadas antes de mirar la prueba (alerta si P ≥ 0,5; 10% más riesgoso)."""
    encabezados = [('', 44), ('', 330)]
    filas = [
        [('77%', VERDE, True), ('de las alertas de demora son reales (alerta si P ≥ 0,5)', CREMA, False)],
        [('47%', AMBAR, True), ('de las demoras se anticipan con esas alertas', CREMA, False)],
        [('39%', AMBAR, True), ('de las demoras caen en el 10% de vuelos más riesgoso', CREMA, False)],
        [('83%', ROJO, True), ('de las cancelaciones caen en el 10% más riesgoso', CREMA, False)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=70)


def tablero_metricas_prueba() -> Image.Image:
    encabezados = [('', 44), ('PSEUDO-R2 MODELO', 200), ('PSEUDO-R2 BASE', 640), ('ACCURACY', 1060), ('PISO TRIVIAL', 1360)]
    filas = [
        [('D', AMBAR, True), ('0,30', VERDE, True), ('0,05', GRIS, True), ('85,6%', AMBAR, True), ('78,5%', GRIS, True)],
        [('C', AMBAR, True), ('0,47', VERDE, True), ('0,02', GRIS, True), ('99,0%', AMBAR, True), ('98,7%', GRIS, True)],
    ]
    return tablero_tabla(encabezados, filas, ancho=1720, alto_fila=70)


# ---------------------------------------------------------------------------------------------------------------
# Diagramas sobre tarjeta crema
# ---------------------------------------------------------------------------------------------------------------
def caja(dibujo: ImageDraw.ImageDraw, x: float, y: float, ancho: float, alto: float, relleno: tuple) -> None:
    dibujo.rounded_rectangle((px(x), px(y), px(x + ancho), px(y + alto)), radius=px(18), fill=relleno)


def flecha(dibujo: ImageDraw.ImageDraw, x_inicio: float, x_fin: float, y: float, color: tuple) -> None:
    dibujo.line((px(x_inicio), px(y), px(x_fin - 18), px(y)), fill=color, width=px(5))
    dibujo.polygon([(px(x_fin), px(y)), (px(x_fin - 24), px(y - 14)), (px(x_fin - 24), px(y + 14))], fill=color)


def flujo_produccion() -> Image.Image:
    """Cada 15 minutos: estado de la red → features → modelos C y D → alertas por riesgo."""
    lienzo = lienzo_transparente(1720, 380)
    dibujo = ImageDraw.Draw(lienzo)
    pasos = [
        ('ESTADO DE LA RED', ['vuelos del BTS', 'METAR', 'avisos de la FAA']),
        ('FEATURES', ['corte a T − 2 h', '7 bloques']),
        ('MODELOS C Y D', ['P(cancela)', 'P(demora | sale)']),
        ('ALERTAS', ['ordenadas por riesgo', 'al centro de operaciones']),
    ]
    ancho_caja, separacion = 370, 80
    for i, (titulo, lineas) in enumerate(pasos):
        x = i * (ancho_caja + separacion)
        caja(dibujo, x, 60, ancho_caja, 300, GRAFITO)
        texto(lienzo, x + 28, 92, titulo, fuente_rotulo(24), AMBAR)
        for j, linea in enumerate(lineas):
            texto(lienzo, x + 28, 160 + j * 50, linea, fuente_texto(28), CREMA)
        if i < len(pasos) - 1:
            flecha(dibujo, x + ancho_caja + 12, x + ancho_caja + separacion - 12, 210, GRAFITO)
    texto(lienzo, 0, 0, 'CADA 15 MINUTOS, PARA LOS VUELOS QUE SALEN EN 2 HORAS', fuente_rotulo(22), (110, 104, 92))
    return lienzo


def particion_temporal() -> Image.Image:
    """Walk-forward: dos pliegues de validación y la prueba mirada una sola vez."""
    lienzo = lienzo_transparente(1720, 470)
    dibujo = ImageDraw.Draw(lienzo)
    anios = ['2022', '2023', '2024', '2025', '2026']
    x_inicio, ancho_anio = 330, 270
    for i, anio in enumerate(anios):
        texto(lienzo, x_inicio + i * ancho_anio + ancho_anio / 2, 0, anio, fuente_rotulo(26), GRAFITO, 'ma')
    filas = [
        ('PLIEGUE 1', [(0, 2, 'ENTRENA', (138, 143, 152)), (2, 3, 'VALIDA', AMBAR)]),
        ('PLIEGUE 2', [(0, 3, 'ENTRENA', (138, 143, 152)), (3, 4, 'VALIDA', AMBAR)]),
        ('MODELO FINAL', [(0, 4, 'ENTRENA', (138, 143, 152)), (4, 4.42, 'PRUEBA', ROJO)]),
    ]
    for j, (nombre, tramos) in enumerate(filas):
        y = 70 + j * 130
        texto(lienzo, 0, y + 45, nombre, fuente_rotulo(26), GRAFITO, 'lm')
        for desde, hasta, rotulo, color in tramos:
            x0, x1 = x_inicio + desde * ancho_anio + 6, x_inicio + hasta * ancho_anio - 6
            caja(dibujo, x0, y, x1 - x0, 90, color)
            color_texto = GRAFITO if color == AMBAR else CREMA
            texto(lienzo, (x0 + x1) / 2, y + 45, rotulo, fuente_rotulo(22), color_texto, 'mm')
    texto(lienzo, x_inicio + 4 * ancho_anio + 60, 440, 'ENE–MAY · UNA SOLA MIRADA', fuente_rotulo(18), ROJO, 'ma')
    return lienzo


def main() -> None:
    DIR_SALIDA.mkdir(exist_ok=True)
    experimentos = pl.read_csv(RUTA_EXPERIMENTOS)
    guardar(portada(), 'portada')
    for codigo, (seccion, estado) in TIRAS.items():
        guardar(tira_de_seccion(codigo, seccion, estado), f'tira_{codigo}')
    guardar(fila_grande('1 DE CADA 5', 200), 'golpe_demora')
    guardar(fila_grande('1 DE CADA 70', 200, ROJO), 'golpe_cancelacion')
    guardar(separador('AP117', 'MODELO', 'EMBARCANDO'), 'separador_modelo')
    guardar(separador('AP137', 'CIERRE', 'ATERRIZADO'), 'separador_cierre')
    guardar(separador('AP200', 'ANEXO', 'A TIEMPO'), 'separador_anexo')
    guardar(linea_de_tiempo_regla(), 'regla_dos_horas')
    guardar(tablero_go_no_go(experimentos), 'tabla_go_no_go')
    guardar(tablero_algoritmos(experimentos), 'tabla_algoritmos')
    guardar(tablero_tabpfn(experimentos), 'tabla_tabpfn')
    guardar(tablero_modelo_final(), 'tabla_modelo_final')
    guardar(tablero_prueba(), 'tabla_prueba')
    guardar(tablero_protagonista(), 'tabla_protagonista')
    guardar(tablero_estados(), 'tabla_estados')
    guardar(flujo_produccion(), 'flujo_produccion')
    guardar(particion_temporal(), 'particion_temporal')
    guardar(tablero_fuentes(), 'tabla_fuentes')
    guardar(tablero_pregunta_negocio(), 'tabla_pregunta_negocio')
    guardar(tablero_cadenas(), 'tabla_cadenas')
    guardar(tablero_negocio(), 'tabla_negocio')
    guardar(tablero_metricas_prueba(), 'tabla_metricas_prueba')
    guardar(fila_grande('19 M VUELOS', 180), 'golpe_recorte')
    guardar(fila_grande('99,2%', 200, ROJO), 'golpe_accuracy')
    guardar(fila_grande('0,06', 200), 'golpe_baseline')


if __name__ == '__main__':
    main()
