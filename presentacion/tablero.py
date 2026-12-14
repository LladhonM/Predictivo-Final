"""Dibuja las piezas de tablero de partidas (split-flap) que usa la presentación de Canva.

El conector de Canva no permite elegir tipografía para el texto nuevo: las letras del tablero
(una por paleta, en ámbar) se dibujan acá como PNG en 4K y se suben como imágenes.
Uso: .venv/bin/python presentacion/tablero.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DIR_SALIDA = Path(__file__).resolve().parent / 'tablero'
ESCALA = 2  # se dibuja en 3840 × 2160 para que se vea nítido en el proyector
ANCHO_PAGINA, ALTO_PAGINA = 1920 * ESCALA, 1080 * ESCALA

FUENTE_PALETA = '/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf'
FUENTE_ROTULO = '/System/Library/Fonts/SFNSMono.ttf'
FUENTE_TEXTO = '/System/Library/Fonts/Avenir Next.ttc'
INDICE_AVENIR_DEMI = 2  # Avenir Next.ttc: 0 negrita, 2 demi, 7 regular

FONDO_ARRIBA, FONDO_ABAJO = (31, 33, 38), (21, 22, 26)
PALETA_ARRIBA, PALETA_MEDIO, PALETA_ABAJO = (24, 26, 30), (17, 18, 21), (11, 12, 14)
BORDE_LUZ = (58, 61, 68)
RANURA = (3, 3, 4)
AMBAR = (255, 176, 0)
CREMA = (244, 238, 225)
GRIS = (150, 156, 166)
VERDE = (47, 184, 114)
ROJO = (229, 72, 77)
COLOR_ESTADO = {'A TIEMPO': VERDE, 'DEMORADO': AMBAR, 'CANCELADO': ROJO, 'EMBARCANDO': AMBAR, 'ATERRIZADO': VERDE}


def px(valor: float) -> int:
    """Convierte una medida de la página de 1920 × 1080 a la imagen escalada."""
    return int(round(valor * ESCALA))


def fuente_paleta(alto: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FUENTE_PALETA, int(alto * 0.86))


def fuente_rotulo(tamanio: int) -> ImageFont.FreeTypeFont:
    letra = ImageFont.truetype(FUENTE_ROTULO, px(tamanio))
    letra.set_variation_by_name('Semibold')
    return letra


def fuente_texto(tamanio: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FUENTE_TEXTO, px(tamanio), index=INDICE_AVENIR_DEMI)


def mezclar(color_a: tuple, color_b: tuple, t: float) -> tuple:
    return tuple(int(a + (b - a) * t) for a, b in zip(color_a, color_b))


def degradado_vertical(ancho: int, alto: int, arriba: tuple, abajo: tuple) -> Image.Image:
    imagen = Image.new('RGB', (ancho, alto))
    dibujo = ImageDraw.Draw(imagen)
    for y in range(alto):
        dibujo.line((0, y, ancho, y), fill=mezclar(arriba, abajo, y / max(1, alto - 1)))
    return imagen


def lienzo_tablero(ancho: int = ANCHO_PAGINA, alto: int = ALTO_PAGINA) -> Image.Image:
    return degradado_vertical(ancho, alto, FONDO_ARRIBA, FONDO_ABAJO)


def mascara_redondeada(ancho: int, alto: int, radio: int) -> Image.Image:
    mascara = Image.new('L', (ancho, alto), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, ancho - 1, alto - 1), radius=radio, fill=255)
    return mascara


def dibujar_letra(paleta: Image.Image, caracter: str, color: tuple) -> None:
    """Letra centrada; la mitad de abajo un poco más oscura, como la aleta en sombra."""
    ancho, alto = paleta.size
    mascara = Image.new('L', paleta.size, 0)
    ImageDraw.Draw(mascara).text((ancho / 2, alto * 0.53), caracter, font=fuente_paleta(alto), fill=255, anchor='mm')
    mitad = alto // 2
    paleta.paste(Image.new('RGB', (ancho, mitad), color), (0, 0), mascara.crop((0, 0, ancho, mitad)))
    sombra = mezclar(color, (0, 0, 0), 0.16)
    paleta.paste(Image.new('RGB', (ancho, alto - mitad), sombra), (0, mitad), mascara.crop((0, mitad, ancho, alto)))


def paleta(ancho: int, alto: int, caracter: str, color: tuple) -> tuple[Image.Image, Image.Image]:
    """Devuelve la imagen de una paleta y su máscara de esquinas redondeadas."""
    mitad = alto // 2
    imagen = Image.new('RGB', (ancho, alto))
    imagen.paste(degradado_vertical(ancho, mitad, PALETA_ARRIBA, PALETA_MEDIO), (0, 0))
    imagen.paste(degradado_vertical(ancho, alto - mitad, PALETA_MEDIO, PALETA_ABAJO), (0, mitad))
    dibujo = ImageDraw.Draw(imagen)
    dibujo.line((0, 0, ancho, 0), fill=BORDE_LUZ, width=max(1, alto // 90))
    if caracter.strip():
        dibujar_letra(imagen, caracter, color)
    grosor = max(2, alto // 45)
    dibujo.rectangle((0, mitad - grosor // 2, ancho, mitad + grosor // 2), fill=RANURA)
    # Muescas del eje a los costados de la ranura, como en los tableros Solari.
    muesca_ancho, muesca_alto = max(2, ancho // 22), max(4, alto // 12)
    for x in (0, ancho - muesca_ancho):
        dibujo.rectangle((x, mitad - muesca_alto // 2, x + muesca_ancho, mitad + muesca_alto // 2), fill=RANURA)
    return imagen, mascara_redondeada(ancho, alto, max(3, ancho // 9))


def medidas_paleta(alto: int) -> tuple[int, int]:
    return int(alto * 0.62), max(3, int(alto * 0.07))


def ancho_fila(texto: str, alto: int) -> int:
    ancho, separacion = medidas_paleta(alto)
    return len(texto) * ancho + (len(texto) - 1) * separacion


def dibujar_fila(lienzo: Image.Image, x: int, y: int, texto: str, alto: int, color: tuple = AMBAR) -> int:
    """Escribe un texto con una paleta por carácter; devuelve el x donde termina."""
    ancho, separacion = medidas_paleta(alto)
    for caracter in texto:
        imagen, mascara = paleta(ancho, alto, caracter, color)
        lienzo.paste(imagen, (x, y), mascara)
        x += ancho + separacion
    return x - separacion


def texto(lienzo: Image.Image, x: float, y: float, contenido: str, letra: ImageFont.FreeTypeFont, color: tuple, ancla: str = 'la') -> None:
    ImageDraw.Draw(lienzo).text((px(x), px(y)), contenido, font=letra, fill=color, anchor=ancla)


def tira_de_seccion(codigo: str, seccion: str, estado: str) -> Image.Image:
    """La tira de arriba de las diapositivas de contenido: AP110 · EDA · DEMORADO."""
    lienzo = lienzo_tablero(ANCHO_PAGINA, px(110))
    alto = px(64)
    y = (lienzo.height - alto) // 2
    x = dibujar_fila(lienzo, px(72), y, codigo, alto)
    dibujar_fila(lienzo, x + px(36), y, seccion, alto)
    x_estado = ANCHO_PAGINA - px(72) - ancho_fila(estado, alto)
    dibujar_fila(lienzo, x_estado, y, estado, alto, COLOR_ESTADO.get(estado, AMBAR))
    return lienzo


# Vuelos reales de DEN el 25/01/2026 alrededor del protagonista, con lo que pasó (prueba).
FILAS_PORTADA = [
    ('13:16', 'DL2235', 'ATL', 'CANCELADO'),
    ('13:25', 'UA 732', 'MSP', 'A TIEMPO'),
    ('13:30', 'F93930', 'PNS', 'DEMORADO'),
    ('13:35', 'UA1812', 'SFO', '?'),
    ('13:45', 'UA 578', 'DFW', 'DEMORADO'),
    ('13:52', 'UA 482', 'RSW', 'A TIEMPO'),
]


def portada() -> Image.Image:
    lienzo = lienzo_tablero()
    dibujo = ImageDraw.Draw(lienzo)
    texto(lienzo, 120, 96, 'SALIDAS', fuente_rotulo(44), AMBAR)
    texto(lienzo, 120, 156, 'DENVER (DEN) · DOMINGO 25 DE ENERO DE 2026', fuente_rotulo(24), GRIS)
    texto(lienzo, 1800, 96, 'HORA ACTUAL', fuente_rotulo(22), GRIS, 'ra')
    dibujar_fila(lienzo, px(1800) - ancho_fila('11:35', px(64)), px(130), '11:35', px(64))

    columnas = {'HORA': 120, 'VUELO': 470, 'DESTINO': 910, 'ESTADO': 1190}
    for nombre, x in columnas.items():
        texto(lienzo, x, 250, nombre, fuente_rotulo(20), GRIS)
    dibujo.line((px(120), px(282), px(1800), px(282)), fill=(52, 55, 62), width=px(1.5))

    alto, paso, y = px(62), px(80), px(300)
    for hora, vuelo, destino, estado in FILAS_PORTADA:
        es_protagonista = estado == '?'
        if es_protagonista:
            dibujo.rounded_rectangle((px(100), y - px(9), px(1820), y + alto + px(9)), radius=px(10), outline=AMBAR, width=px(3))
        dibujar_fila(lienzo, px(columnas['HORA']), y, hora, alto)
        dibujar_fila(lienzo, px(columnas['VUELO']), y, vuelo, alto)
        dibujar_fila(lienzo, px(columnas['DESTINO']), y, destino, alto)
        dibujar_fila(lienzo, px(columnas['ESTADO']), y, estado.ljust(9), alto, COLOR_ESTADO.get(estado, AMBAR))
        y += paso

    dibujar_fila(lienzo, px(120), px(830), '¿SALE A HORARIO?', px(92))
    return lienzo


def main() -> None:
    DIR_SALIDA.mkdir(exist_ok=True)
    portada().save(DIR_SALIDA / 'muestra_portada.png')
    tira_de_seccion('AP110', 'EDA', 'DEMORADO').save(DIR_SALIDA / 'muestra_tira.png')


if __name__ == '__main__':
    main()
