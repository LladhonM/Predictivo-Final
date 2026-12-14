# Fase 1 — Adquisición de datos: plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: usar superpowers:subagent-driven-development (recomendado) o superpowers:executing-plans para ejecutar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento.

**Objetivo:** dejar en `data/processed/` los vuelos del BTS (2022-01 a 2026-09) en parquet, la tabla de aeropuertos con zona horaria y estación meteorológica, el METAR horario, la tabla de aviones de la FAA y los 30 aeropuertos del recorte, más un reporte que verifique todo.

**Arquitectura:** un script por fuente en `src/`, cada uno con funciones chicas y testeables y un `main()` que orquesta. Las descargas se pueden reanudar y reintentan solas cuando el servidor falla. Los datos crudos van a `data/raw/` y los procesados, a `data/processed/`.

**Stack:** Python 3.13, polars, pyarrow, requests y pytest.

**Spec:** `docs/spec_diseno.md` (§3 Datos).

**Fases siguientes (cada una tendrá su propio plan, escrito cuando existan los datos de la anterior):** 2 = features con corte a 2 horas y tests anti-*leakage*; 3 = EDA; 4 = modelado (C y D); 5 = entrega (scripts de la consigna y presentación en Canva).

## Restricciones globales

- Todos los comandos se corren desde la raíz `Final Predictivo Vuelos/` con `.venv/bin/python`.
- Estilo `codigo-legible-max`: identificadores en español sin acentos, comillas simples, funciones cortas, comentarios que explican por qué y `pathlib`.
- La carpeta **no es un repositorio git**, así que no hay pasos de commit. El progreso se registra en `ESTADO.md` (tarea 8).
- **BTS:** como máximo **2 descargas simultáneas** (el 2026-12-13 el servidor cortó todas las conexiones después de abrir 4).
- **IEM:** pedidos **secuenciales**, con una pausa de 1 segundo entre pedidos.
- **Registro de la FAA:** solo se leen columnas del avión; nunca nombre ni dirección del dueño.
- El token de TabPFN no aparece en ningún archivo (no se usa en esta fase).
- Período: `PRIMER_MES = (2022, 1)` y `ULTIMO_MES = (2026, 9)`. Selección de aeropuertos: años 2022–2024, `CANTIDAD_AEROPUERTOS = 30`.

## Archivos

| Archivo | Responsabilidad |
|---|---|
| `requirements.txt`, `pytest.ini` | Entorno y configuración de tests |
| `src/config.py` | Rutas y constantes del período |
| `src/utilidades.py` | `vacio_a_nulo`: limpieza de texto compartida |
| `src/convertir_bts.py` | Zip mensual del BTS → parquet tipado |
| `src/descargar_bts.py` | Descarga reanudable con reintentos; convierte y borra el zip |
| `src/procesar_registro_faa.py` | Registro de la FAA → `aviones_faa.parquet` |
| `src/descargar_aeropuertos.py` | Estaciones de IEM y mapeo de códigos BTS → `aeropuertos.parquet` |
| `src/descargar_clima.py` | METAR por estación y año → `clima_metar.parquet` |
| `src/seleccionar_aeropuertos.py` | Los 30 aeropuertos de origen del recorte |
| `src/verificar_adquisicion.py` | `reports/adquisicion_datos.md` |
| `tests/test_*.py` | Un archivo de tests por módulo |

---

### Tarea 1: Entorno y configuración

**Archivos:**
- Crear: `requirements.txt`, `pytest.ini`, `src/config.py`, `src/utilidades.py`
- Test: `tests/test_utilidades.py`

**Interfaces:**
- Produce: las constantes de `config.py` (las usan todas las tareas) y `utilidades.vacio_a_nulo(columna: str) -> pl.Expr`.

- [ ] **Paso 1: Crear el entorno**

`requirements.txt`:
```
polars>=1.0
pyarrow
requests
pytest
```

`pytest.ini`:
```ini
[pytest]
pythonpath = src
testpaths = tests
```

Correr:
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
Esperado: instala sin errores.

- [ ] **Paso 2: Escribir `src/config.py`**

```python
"""Rutas y constantes compartidas por todos los scripts del proyecto."""
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATA_RAW = RAIZ / 'data' / 'raw'
DATA_PROCESSED = RAIZ / 'data' / 'processed'
REPORTS = RAIZ / 'reports'

DIR_BTS_ZIP = DATA_RAW / 'bts'
DIR_BTS_PARQUET = DATA_PROCESSED / 'bts'
DIR_CLIMA_CSV = DATA_RAW / 'clima'
ZIP_REGISTRO_FAA = DATA_RAW / 'faa_registro' / 'ReleasableAircraft.zip'

RUTA_AEROPUERTOS = DATA_PROCESSED / 'aeropuertos.parquet'
RUTA_CLIMA = DATA_PROCESSED / 'clima_metar.parquet'
RUTA_AVIONES = DATA_PROCESSED / 'aviones_faa.parquet'
RUTA_AEROPUERTOS_PRINCIPALES = DATA_PROCESSED / 'aeropuertos_principales.csv'

# Período del proyecto (spec §3.2): de enero de 2022 a septiembre de 2026.
PRIMER_MES = (2022, 1)
ULTIMO_MES = (2026, 9)
PRIMER_DIA_FUERA_DEL_PERIODO = date(2026, 10, 1)

# Los 30 aeropuertos se eligen solo con años de entrenamiento (spec §3.2).
ANIOS_SELECCION_AEROPUERTOS = [2022, 2023, 2024]
CANTIDAD_AEROPUERTOS = 30
```

- [ ] **Paso 3: Escribir el test de `vacio_a_nulo`**

`tests/test_utilidades.py`:
```python
import polars as pl

from utilidades import vacio_a_nulo


def test_vacio_a_nulo_recorta_espacios_y_anula_vacios():
    df = pl.DataFrame({'texto': ['  N100 ', '', '   ', None]})

    resultado = df.select(vacio_a_nulo('texto'))['texto'].to_list()

    assert resultado == ['N100', None, None, None]
```

- [ ] **Paso 4: Correr el test y verificar que falla**

Correr: `.venv/bin/python -m pytest tests/test_utilidades.py -v`
Esperado: FAIL con `ModuleNotFoundError: No module named 'utilidades'`.

- [ ] **Paso 5: Escribir `src/utilidades.py`**

```python
"""Funciones chicas compartidas por varios scripts."""
import polars as pl


def vacio_a_nulo(columna: str) -> pl.Expr:
    """Recorta espacios y convierte el texto vacío en nulo (BTS y FAA rellenan con espacios o comillas vacías)."""
    recortado = pl.col(columna).str.strip_chars()
    return pl.when(recortado == '').then(None).otherwise(recortado).alias(columna)
```

- [ ] **Paso 6: Correr el test y verificar que pasa**

Correr: `.venv/bin/python -m pytest tests/test_utilidades.py -v`
Esperado: PASS.

---

### Tarea 2: Conversión del zip mensual del BTS a parquet

**Archivos:**
- Crear: `src/convertir_bts.py`
- Test: `tests/test_convertir_bts.py`

**Interfaces:**
- Consume: `config.DIR_BTS_PARQUET` y `utilidades.vacio_a_nulo`.
- Produce: `ruta_parquet_del_mes(anio: int, mes: int) -> Path` y `convertir_mes_a_parquet(ruta_zip: Path, ruta_parquet: Path) -> int` (devuelve la cantidad de vuelos).

Formato verificado en el CSV real de 2026-09: todos los campos de texto vienen entre comillas, incluidas las horas (`"1640"`); los decimales vienen como `-8.00`; los nulos numéricos están vacíos (`,,`) y los de texto, como `""`. `Cancelled` y `Diverted` vienen como `0.00` o `1.00`.

- [ ] **Paso 1: Escribir los tests**

`tests/test_convertir_bts.py`:
```python
import zipfile

import polars as pl

from convertir_bts import convertir_mes_a_parquet

ENCABEZADO = (
    '"FlightDate","Reporting_Airline","Tail_Number","Flight_Number_Reporting_Airline",'
    '"Origin","OriginState","Dest","DestState","CRSDepTime","DepTime","DepDelay",'
    '"CRSArrTime","ArrTime","ArrDelay","Cancelled","CancellationCode","Diverted",'
    '"CRSElapsedTime","Distance","CarrierDelay","WeatherDelay","NASDelay",'
    '"SecurityDelay","LateAircraftDelay","Div1Airport"'
)
VUELO_NORMAL = (
    '2026-09-09,"DL","N693DL","1372","MCO","FL","ATL","GA","1640","1632",-8.00,'
    '"1825","1753",-32.00,0.00,"",0.00,105.00,404.00,,,,,,""'
)
VUELO_CANCELADO = (
    '2026-09-10,"DL","N100DL","200","ATL","GA","ORD","IL","0705","",,'
    '"0830","",,1.00,"B",0.00,145.00,606.00,,,,,,""'
)


def crear_zip_de_prueba(carpeta):
    ruta_zip = carpeta / 'mes.zip'
    contenido = '\n'.join([ENCABEZADO, VUELO_NORMAL, VUELO_CANCELADO]) + '\n'
    with zipfile.ZipFile(ruta_zip, 'w') as archivo:
        archivo.writestr('On_Time_Reporting_(1987_present)_2026_9.csv', contenido)
        archivo.writestr('readme.html', '<html></html>')
    return ruta_zip


def test_convierte_tipos_y_descarta_columnas_no_usadas(tmp_path):
    ruta_parquet = tmp_path / 'mes.parquet'

    filas = convertir_mes_a_parquet(crear_zip_de_prueba(tmp_path), ruta_parquet)
    vuelos = pl.read_parquet(ruta_parquet)

    assert filas == 2
    assert 'Div1Airport' not in vuelos.columns
    assert vuelos.schema['FlightDate'] == pl.Date
    assert vuelos.schema['CRSDepTime'] == pl.Int16
    assert vuelos.schema['Cancelled'] == pl.Int8
    assert vuelos['CRSDepTime'].to_list() == [1640, 705]
    assert vuelos['DepDelay'].to_list() == [-8.0, None]


def test_cancelado_tiene_codigo_y_horas_reales_nulas(tmp_path):
    ruta_parquet = tmp_path / 'mes.parquet'
    convertir_mes_a_parquet(crear_zip_de_prueba(tmp_path), ruta_parquet)

    cancelado = pl.read_parquet(ruta_parquet).filter(pl.col('Cancelled') == 1)

    assert cancelado['CancellationCode'].to_list() == ['B']
    assert cancelado['DepTime'].to_list() == [None]
    assert cancelado['Tail_Number'].to_list() == ['N100DL']


def test_no_deja_archivo_temporal(tmp_path):
    ruta_parquet = tmp_path / 'mes.parquet'
    convertir_mes_a_parquet(crear_zip_de_prueba(tmp_path), ruta_parquet)

    assert not (tmp_path / 'mes.parquet.tmp').exists()
```

- [ ] **Paso 2: Correr los tests y verificar que fallan**

Correr: `.venv/bin/python -m pytest tests/test_convertir_bts.py -v`
Esperado: FAIL con `ModuleNotFoundError: No module named 'convertir_bts'`.

- [ ] **Paso 3: Escribir `src/convertir_bts.py`**

```python
"""Convierte un zip mensual del BTS a parquet con solo las columnas del proyecto."""
import io
import zipfile
from pathlib import Path

import polars as pl

from config import DIR_BTS_PARQUET
from utilidades import vacio_a_nulo

COLUMNAS_TEXTO = ['Reporting_Airline', 'Tail_Number', 'Origin', 'OriginState', 'Dest', 'DestState', 'CancellationCode']
# Horas locales en formato hhmm; pueden valer 2400.
COLUMNAS_HORA = ['CRSDepTime', 'DepTime', 'CRSArrTime', 'ArrTime']
COLUMNAS_DECIMALES = [
    'DepDelay', 'ArrDelay', 'CRSElapsedTime', 'Distance',
    # Causas de demora: solo para EDA, prohibidas como feature (spec §4.3).
    'CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay', 'LateAircraftDelay',
]
# Vienen como "0.00" o "1.00".
COLUMNAS_INDICADORAS = ['Cancelled', 'Diverted']

COLUMNAS_A_LEER = (
    ['FlightDate', 'Flight_Number_Reporting_Airline']
    + COLUMNAS_TEXTO + COLUMNAS_HORA + COLUMNAS_DECIMALES + COLUMNAS_INDICADORAS
)


def ruta_parquet_del_mes(anio: int, mes: int) -> Path:
    return DIR_BTS_PARQUET / f'bts_{anio}_{mes:02d}.parquet'


def leer_csv_del_zip(ruta_zip: Path) -> pl.DataFrame:
    """Lee el único CSV del zip como texto, sin descomprimirlo a disco."""
    with zipfile.ZipFile(ruta_zip) as archivo:
        nombres_csv = [nombre for nombre in archivo.namelist() if nombre.endswith('.csv')]
        if len(nombres_csv) != 1:
            raise ValueError(f'Se esperaba un CSV en {ruta_zip.name} y hay {len(nombres_csv)}')
        contenido = archivo.read(nombres_csv[0])
    return pl.read_csv(io.BytesIO(contenido), columns=COLUMNAS_A_LEER, infer_schema=False)


def tipar_columnas(crudo: pl.DataFrame) -> pl.DataFrame:
    expresiones = [
        vacio_a_nulo('FlightDate').str.to_date('%Y-%m-%d'),
        vacio_a_nulo('Flight_Number_Reporting_Airline').cast(pl.Int32),
    ]
    for columna in COLUMNAS_TEXTO:
        expresiones.append(vacio_a_nulo(columna))
    for columna in COLUMNAS_HORA:
        expresiones.append(vacio_a_nulo(columna).cast(pl.Int16))
    for columna in COLUMNAS_DECIMALES:
        expresiones.append(vacio_a_nulo(columna).cast(pl.Float32))
    for columna in COLUMNAS_INDICADORAS:
        expresiones.append(vacio_a_nulo(columna).cast(pl.Float32).cast(pl.Int8))
    return crudo.select(expresiones)


def convertir_mes_a_parquet(ruta_zip: Path, ruta_parquet: Path) -> int:
    vuelos = tipar_columnas(leer_csv_del_zip(ruta_zip))
    # Se escribe a un temporal y se renombra: el parquet aparece completo o no aparece.
    temporal = ruta_parquet.with_suffix('.parquet.tmp')
    vuelos.write_parquet(temporal, compression='zstd')
    temporal.rename(ruta_parquet)
    return vuelos.height
```

- [ ] **Paso 4: Correr los tests y verificar que pasan**

Correr: `.venv/bin/python -m pytest tests/test_convertir_bts.py -v`
Esperado: 3 PASS.

- [ ] **Paso 5: Probar con el mes real de muestra (2026-09)**

El zip de muestra de la etapa de verificación está en `/private/tmp/claude-501/s/956665326618/scratchpad/bts_muestra/m.zip`. Moverlo con el nombre que usa el pipeline, así la tarea 3 lo convierte sin volver a bajarlo:
```bash
mkdir -p data/raw/bts data/processed/bts
mv /private/tmp/claude-501/s/956665326618/scratchpad/bts_muestra/m.zip data/raw/bts/bts_2026_09.zip
.venv/bin/python - <<'EOF'
import sys
from pathlib import Path
sys.path.insert(0, 'src')
from convertir_bts import convertir_mes_a_parquet

salida = Path('/private/tmp/claude-501/s/956665326618/scratchpad/prueba_2026_09.parquet')
print(convertir_mes_a_parquet(Path('data/raw/bts/bts_2026_09.zip'), salida))
salida.unlink()
EOF
```
Esperado: `570266`. El parquet de prueba se borra después; el zip queda en `data/raw/bts/` para la tarea 3.

---

### Tarea 3: Descarga reanudable del BTS

**Archivos:**
- Crear: `src/descargar_bts.py`
- Test: `tests/test_descargar_bts.py`

**Interfaces:**
- Consume: `convertir_bts.convertir_mes_a_parquet`, `convertir_bts.ruta_parquet_del_mes`, `config.PRIMER_MES`, `config.ULTIMO_MES`, `config.DIR_BTS_ZIP` y `config.DIR_BTS_PARQUET`.
- Produce: `data/processed/bts/bts_AAAA_MM.parquet` para los 57 meses. Funciones: `url_del_mes(anio, mes) -> str`, `meses_del_periodo(primer_mes, ultimo_mes) -> list[tuple[int, int]]` y `es_zip_valido(ruta) -> bool` (las reusa la tarea 8).

- [ ] **Paso 1: Escribir los tests**

`tests/test_descargar_bts.py`:
```python
import io
import zipfile

import requests

from descargar_bts import descargar_con_reanudacion, es_zip_valido, meses_del_periodo, url_del_mes


class RespuestaFalsa:
    def __init__(self, contenido: bytes, status_code: int):
        self.contenido = contenido
        self.status_code = status_code

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f'HTTP {self.status_code}')

    def iter_content(self, chunk_size):
        for inicio in range(0, len(self.contenido), chunk_size):
            yield self.contenido[inicio:inicio + chunk_size]


class SesionFalsa:
    """Simula un servidor que respeta el encabezado Range."""

    def __init__(self, archivo_completo: bytes):
        self.archivo_completo = archivo_completo
        self.encabezados_recibidos = []

    def get(self, url, headers=None, stream=False, timeout=None):
        encabezados = headers or {}
        self.encabezados_recibidos.append(encabezados)
        rango = encabezados.get('Range')
        if rango is None:
            return RespuestaFalsa(self.archivo_completo, 200)
        desde = int(rango.removeprefix('bytes=').removesuffix('-'))
        if desde >= len(self.archivo_completo):
            return RespuestaFalsa(b'', 416)
        return RespuestaFalsa(self.archivo_completo[desde:], 206)


def zip_en_memoria() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archivo:
        archivo.writestr('datos.csv', 'a,b\n1,2\n' * 1000)
    return buffer.getvalue()


def test_url_del_mes_sin_cero_a_la_izquierda():
    assert url_del_mes(2022, 1).endswith('_1987_present_2022_1.zip')


def test_meses_del_periodo_cruza_el_anio():
    assert meses_del_periodo((2022, 11), (2023, 2)) == [(2022, 11), (2022, 12), (2023, 1), (2023, 2)]


def test_periodo_del_proyecto_tiene_57_meses():
    assert len(meses_del_periodo((2022, 1), (2026, 9))) == 57


def test_descarga_completa(tmp_path):
    contenido = zip_en_memoria()
    destino = tmp_path / 'mes.zip'

    descargar_con_reanudacion('http://falso', destino, SesionFalsa(contenido))

    assert destino.read_bytes() == contenido
    assert es_zip_valido(destino)


def test_reanuda_desde_el_archivo_parcial(tmp_path):
    contenido = zip_en_memoria()
    destino = tmp_path / 'mes.zip'
    (tmp_path / 'mes.zip.part').write_bytes(contenido[:100])
    sesion = SesionFalsa(contenido)

    descargar_con_reanudacion('http://falso', destino, sesion)

    assert sesion.encabezados_recibidos == [{'Range': 'bytes=100-'}]
    assert destino.read_bytes() == contenido


def test_parcial_ya_completo_se_renombra(tmp_path):
    contenido = zip_en_memoria()
    destino = tmp_path / 'mes.zip'
    (tmp_path / 'mes.zip.part').write_bytes(contenido)

    descargar_con_reanudacion('http://falso', destino, SesionFalsa(contenido))

    assert destino.read_bytes() == contenido


def test_zip_truncado_no_es_valido(tmp_path):
    ruta = tmp_path / 'roto.zip'
    ruta.write_bytes(zip_en_memoria()[:200])

    assert not es_zip_valido(ruta)
```

- [ ] **Paso 2: Correr los tests y verificar que fallan**

Correr: `.venv/bin/python -m pytest tests/test_descargar_bts.py -v`
Esperado: FAIL con `ModuleNotFoundError: No module named 'descargar_bts'`.

- [ ] **Paso 3: Escribir `src/descargar_bts.py`**

```python
"""Descarga reanudable de los archivos mensuales del BTS; convierte cada mes a parquet y borra el zip."""
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from config import DIR_BTS_PARQUET, DIR_BTS_ZIP, PRIMER_MES, ULTIMO_MES
from convertir_bts import convertir_mes_a_parquet, ruta_parquet_del_mes

URL_BASE = 'https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_'
TAMANIO_BLOQUE = 1024 * 1024  # bytes por escritura
TIMEOUT_SEGUNDOS = 120
# El 2026-12-13 el servidor cortó todas las conexiones tras abrir 4 en paralelo.
DESCARGAS_SIMULTANEAS = 2
# Esperas crecientes: el sitio puede estar caído horas. En total, unas 8 horas por mes.
ESPERAS_ENTRE_REINTENTOS = [30, 60, 120, 300, 600, 900, 1800, 3600, 3600, 3600, 3600, 3600, 3600, 3600]
ERRORES_DE_RED = (requests.ConnectionError, requests.Timeout, requests.HTTPError, requests.exceptions.ChunkedEncodingError)


def url_del_mes(anio: int, mes: int) -> str:
    return f'{URL_BASE}{anio}_{mes}.zip'


def meses_del_periodo(primer_mes: tuple[int, int], ultimo_mes: tuple[int, int]) -> list[tuple[int, int]]:
    meses = []
    anio, mes = primer_mes
    while (anio, mes) <= ultimo_mes:
        meses.append((anio, mes))
        mes += 1
        if mes == 13:
            anio, mes = anio + 1, 1
    return meses


def es_zip_valido(ruta: Path) -> bool:
    if not ruta.exists() or not zipfile.is_zipfile(ruta):
        return False
    with zipfile.ZipFile(ruta) as archivo:
        return archivo.testzip() is None


def descargar_con_reanudacion(url: str, destino: Path, sesion) -> None:
    """Descarga a destino.part y, si ya existe un parcial, pide solo los bytes que faltan."""
    parcial = destino.with_suffix(destino.suffix + '.part')
    bytes_previos = parcial.stat().st_size if parcial.exists() else 0
    encabezados = {'Range': f'bytes={bytes_previos}-'} if bytes_previos else {}

    with sesion.get(url, headers=encabezados, stream=True, timeout=TIMEOUT_SEGUNDOS) as respuesta:
        # 416: el parcial ya tenía el archivo entero (se cortó justo antes de renombrar).
        if respuesta.status_code == 416:
            parcial.rename(destino)
            return
        respuesta.raise_for_status()
        # 200 en vez de 206: el servidor ignoró el Range y manda el archivo desde el principio.
        modo = 'ab' if respuesta.status_code == 206 else 'wb'
        with open(parcial, modo) as salida:
            for bloque in respuesta.iter_content(chunk_size=TAMANIO_BLOQUE):
                salida.write(bloque)

    parcial.rename(destino)


def obtener_zip_valido(anio: int, mes: int, destino: Path, sesion) -> bool:
    """Reintenta con esperas crecientes hasta tener un zip íntegro. Devuelve False si se agotan los intentos."""
    for intento, espera in enumerate(ESPERAS_ENTRE_REINTENTOS, start=1):
        if es_zip_valido(destino):
            return True
        destino.unlink(missing_ok=True)
        try:
            descargar_con_reanudacion(url_del_mes(anio, mes), destino, sesion)
        except ERRORES_DE_RED as error:
            print(f'{anio}-{mes:02d}: intento {intento} falló ({type(error).__name__}); espero {espera} s', flush=True)
            time.sleep(espera)
    return es_zip_valido(destino)


def procesar_mes(anio: int, mes: int) -> str:
    if ruta_parquet_del_mes(anio, mes).exists():
        return f'{anio}-{mes:02d}: ya estaba convertido'

    destino = DIR_BTS_ZIP / f'bts_{anio}_{mes:02d}.zip'
    with requests.Session() as sesion:
        if not obtener_zip_valido(anio, mes, destino, sesion):
            return f'{anio}-{mes:02d}: FALLÓ, se agotaron los reintentos'

    filas = convertir_mes_a_parquet(destino, ruta_parquet_del_mes(anio, mes))
    destino.unlink()
    return f'{anio}-{mes:02d}: {filas:,} vuelos'


def main() -> None:
    DIR_BTS_ZIP.mkdir(parents=True, exist_ok=True)
    DIR_BTS_PARQUET.mkdir(parents=True, exist_ok=True)
    meses = meses_del_periodo(PRIMER_MES, ULTIMO_MES)
    with ThreadPoolExecutor(max_workers=DESCARGAS_SIMULTANEAS) as ejecutor:
        for resultado in ejecutor.map(lambda anio_mes: procesar_mes(*anio_mes), meses):
            print(resultado, flush=True)


if __name__ == '__main__':
    main()
```

- [ ] **Paso 4: Correr los tests y verificar que pasan**

Correr: `.venv/bin/python -m pytest tests/test_descargar_bts.py -v`
Esperado: 7 PASS.

- [ ] **Paso 5: Lanzar la descarga en segundo plano**

```bash
nohup .venv/bin/python src/descargar_bts.py > data/raw/bts/descarga.log 2>&1 &
```
Esperado: la primera línea del log es `2026-09: 570,266 vuelos` (usa el zip de muestra) o mensajes de reintento si el sitio sigue caído. El proceso termina solo cuando están los 57 meses. Si se corta, se vuelve a lanzar el mismo comando: retoma donde quedó.

---

### Tarea 4: Tabla de aviones del registro de la FAA

**Archivos:**
- Crear: `src/procesar_registro_faa.py`
- Test: `tests/test_procesar_registro_faa.py`

**Interfaces:**
- Consume: `config.ZIP_REGISTRO_FAA`, `config.RUTA_AVIONES` y `utilidades.vacio_a_nulo`.
- Produce: `construir_tabla_aviones(ruta_zip: Path) -> pl.DataFrame`, con columnas `matricula` (str, con la "N"), `anio_fabricacion` (Int16), `fabricante`, `modelo`, `motores` (Int16), `asientos` (Int16) y `fuente` ('vigente' o 'baja'). Archivo: `data/processed/aviones_faa.parquet`.

Formato verificado en el zip real (2026-12-11): los archivos empiezan con BOM, tienen finales de línea CRLF y rellenan cada campo con espacios. Cada línea termina en coma, así que queda una columna vacía al final. `DEREG.txt` tiene una sola fila con una coma de más (N54096, un avión chico): se tolera con `truncate_ragged_lines`.

- [ ] **Paso 1: Escribir los tests**

`tests/test_procesar_registro_faa.py`:
```python
import zipfile

from procesar_registro_faa import construir_tabla_aviones

MASTER = (
    '﻿N-NUMBER,SERIAL NUMBER,MFR MDL CODE,ENG MFR MDL,YEAR MFR,NAME,\r\n'
    '100  ,5334      ,1384013,17003,2015,DUENIO UNO      ,\r\n'
    '200AA,9         ,1384013,17003,    ,DUENIO DOS      ,\r\n'
)
DEREG = (
    '﻿N-NUMBER,SERIAL-NUMBER,MFR-MDL-CODE,STATUS-CODE,NAME,YEAR-MFR,CANCEL-DATE,\r\n'
    '100  ,1111      ,9999999,V ,VIEJO DUENIO     ,1990,20100101,\r\n'
    '300BB,2222      ,1384013,V ,OTRO             ,2008,20230105,\r\n'
    '300BB,2222      ,1384013,V ,OTRO             ,2001,20180301,\r\n'
)
ACFTREF = (
    '﻿CODE,MFR,MODEL,TYPE-ACFT,NO-ENG,NO-SEATS,\r\n'
    '1384013,BOEING                        ,737-8               ,5,02,189,\r\n'
)


def crear_zip_faa(carpeta):
    ruta_zip = carpeta / 'ReleasableAircraft.zip'
    with zipfile.ZipFile(ruta_zip, 'w') as archivo:
        archivo.writestr('MASTER.txt', MASTER)
        archivo.writestr('DEREG.txt', DEREG)
        archivo.writestr('ACFTREF.txt', ACFTREF)
    return ruta_zip


def fila_de(aviones, matricula):
    return aviones.filter(aviones['matricula'] == matricula).to_dicts()


def test_el_registro_vigente_manda_sobre_la_baja(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    filas = fila_de(aviones, 'N100')

    assert len(filas) == 1
    assert filas[0]['fuente'] == 'vigente'
    assert filas[0]['anio_fabricacion'] == 2015
    assert filas[0]['fabricante'] == 'BOEING'
    assert filas[0]['asientos'] == 189


def test_sin_vigente_usa_la_baja_mas_reciente(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    filas = fila_de(aviones, 'N300BB')

    assert len(filas) == 1
    assert filas[0]['fuente'] == 'baja'
    assert filas[0]['anio_fabricacion'] == 2008


def test_anio_vacio_queda_nulo(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    assert fila_de(aviones, 'N200AA')[0]['anio_fabricacion'] is None


def test_no_incluye_datos_del_duenio(tmp_path):
    aviones = construir_tabla_aviones(crear_zip_faa(tmp_path))

    assert set(aviones.columns) == {'matricula', 'anio_fabricacion', 'fabricante', 'modelo', 'motores', 'asientos', 'fuente'}
```

- [ ] **Paso 2: Correr los tests y verificar que fallan**

Correr: `.venv/bin/python -m pytest tests/test_procesar_registro_faa.py -v`
Esperado: FAIL con `ModuleNotFoundError`.

- [ ] **Paso 3: Escribir `src/procesar_registro_faa.py`**

```python
"""Arma una tabla de aviones por matrícula con el registro de la FAA, sin datos de los dueños."""
import io
import zipfile
from pathlib import Path

import polars as pl

from config import RUTA_AVIONES, ZIP_REGISTRO_FAA
from utilidades import vacio_a_nulo

# Solo columnas del avión: el registro también trae nombre y dirección del dueño, que no se leen.
COLUMNAS_VIGENTES = {'N-NUMBER': 'n_number', 'MFR MDL CODE': 'codigo_modelo', 'YEAR MFR': 'anio_fabricacion'}
COLUMNAS_BAJAS = {
    'N-NUMBER': 'n_number',
    'MFR-MDL-CODE': 'codigo_modelo',
    'YEAR-MFR': 'anio_fabricacion',
    'CANCEL-DATE': 'fecha_baja',
}
COLUMNAS_MODELOS = {'CODE': 'codigo_modelo', 'MFR': 'fabricante', 'MODEL': 'modelo', 'NO-ENG': 'motores', 'NO-SEATS': 'asientos'}


def leer_tabla_del_zip(ruta_zip: Path, nombre_archivo: str, columnas: dict[str, str]) -> pl.DataFrame:
    with zipfile.ZipFile(ruta_zip) as archivo:
        # Los archivos empiezan con BOM; los caracteres raros solo aparecen en campos que no se usan.
        texto = archivo.read(nombre_archivo).decode('utf-8-sig', errors='replace')
    crudo = pl.read_csv(
        io.StringIO(texto),
        columns=list(columnas),
        infer_schema=False,
        truncate_ragged_lines=True,
    )
    return crudo.select([vacio_a_nulo(original).alias(nuevo) for original, nuevo in columnas.items()])


def combinar_vigentes_y_bajas(vigentes: pl.DataFrame, bajas: pl.DataFrame) -> pl.DataFrame:
    """Si la matrícula está vigente manda ese registro; si no, la baja más reciente."""
    bajas_recientes = (
        bajas.sort('fecha_baja', descending=True, nulls_last=True)
        .unique(subset='n_number', keep='first', maintain_order=True)
        .drop('fecha_baja')
    )
    bajas_sin_vigente = bajas_recientes.join(vigentes.select('n_number'), on='n_number', how='anti')
    return pl.concat([
        vigentes.with_columns(fuente=pl.lit('vigente')),
        bajas_sin_vigente.with_columns(fuente=pl.lit('baja')),
    ])


def construir_tabla_aviones(ruta_zip: Path) -> pl.DataFrame:
    vigentes = leer_tabla_del_zip(ruta_zip, 'MASTER.txt', COLUMNAS_VIGENTES)
    bajas = leer_tabla_del_zip(ruta_zip, 'DEREG.txt', COLUMNAS_BAJAS)
    modelos = leer_tabla_del_zip(ruta_zip, 'ACFTREF.txt', COLUMNAS_MODELOS)

    aviones = combinar_vigentes_y_bajas(vigentes, bajas).join(modelos, on='codigo_modelo', how='left')
    # strict=False: un año o un número de asientos no numérico queda nulo; se cuenta en el reporte (tarea 8).
    return aviones.select(
        (pl.lit('N') + pl.col('n_number')).alias('matricula'),
        pl.col('anio_fabricacion').cast(pl.Int16, strict=False),
        'fabricante',
        'modelo',
        pl.col('motores').cast(pl.Int16, strict=False),
        pl.col('asientos').cast(pl.Int16, strict=False),
        'fuente',
    )


def main() -> None:
    aviones = construir_tabla_aviones(ZIP_REGISTRO_FAA)
    RUTA_AVIONES.parent.mkdir(parents=True, exist_ok=True)
    aviones.write_parquet(RUTA_AVIONES)
    print(aviones.group_by('fuente').len())


if __name__ == '__main__':
    main()
```

- [ ] **Paso 4: Correr los tests y verificar que pasan**

Correr: `.venv/bin/python -m pytest tests/test_procesar_registro_faa.py -v`
Esperado: 4 PASS.

- [ ] **Paso 5: Correr con el registro real**

Correr: `.venv/bin/python src/procesar_registro_faa.py`
Esperado: un conteo con unas 320.000 matrículas vigentes y varios cientos de miles dadas de baja. Se escribe `data/processed/aviones_faa.parquet`.

---

### Tarea 5: Aeropuertos (zona horaria y estación de IEM)

**Archivos:**
- Crear: `src/descargar_aeropuertos.py`
- Test: `tests/test_descargar_aeropuertos.py`

**Interfaces:**
- Consume: `config.DIR_BTS_PARQUET` y `config.RUTA_AEROPUERTOS`.
- Produce: `data/processed/aeropuertos.parquet`, con columnas `codigo_bts`, `estacion_iem` (nula si no hay match), `nombre`, `lat`, `lon` y `tzname`. Funciones: `estaciones_de_la_red(geojson: dict, red: str) -> list[dict]` y `mapear_aeropuertos(codigos_bts: list[str], estaciones: pl.DataFrame) -> pl.DataFrame`.

Verificado el 2026-12-13: la URL es `https://mesonet.agron.iastate.edu/geojson/network/{ESTADO}_ASOS.geojson`. Cada *feature* tiene `id`, `properties.sname`, `properties.tzname` y `geometry.coordinates = [lon, lat]`. En los estados continentales el `id` es el código de 3 letras (ORD). En Alaska y Hawái es el OACI con P (PANC, PHNL). En Puerto Rico (TJSJ, TJBQ, TJPS), Islas Vírgenes (TIST, TISX) y Guam (PGUM) el OACI no se deriva del IATA. `DC_ASOS` no existe.

- [ ] **Paso 1: Escribir los tests**

`tests/test_descargar_aeropuertos.py`:
```python
import polars as pl

from descargar_aeropuertos import estaciones_de_la_red, mapear_aeropuertos

GEOJSON_DE_PRUEBA = {
    'features': [
        {'id': 'ORD', 'properties': {'sname': 'Chicago OHare', 'tzname': 'America/Chicago'},
         'geometry': {'type': 'Point', 'coordinates': [-87.9, 41.98]}},
        {'id': 'PANC', 'properties': {'sname': 'Anchorage', 'tzname': 'America/Anchorage'},
         'geometry': {'type': 'Point', 'coordinates': [-149.99, 61.17]}},
        {'id': 'TJSJ', 'properties': {'sname': 'San Juan', 'tzname': 'America/Puerto_Rico'},
         'geometry': {'type': 'Point', 'coordinates': [-66.0, 18.44]}},
    ]
}


def estaciones_de_prueba() -> pl.DataFrame:
    return pl.DataFrame(estaciones_de_la_red(GEOJSON_DE_PRUEBA, 'XX_ASOS'))


def test_lee_coordenadas_en_orden_lon_lat():
    ord_ = estaciones_de_la_red(GEOJSON_DE_PRUEBA, 'IL_ASOS')[0]

    assert ord_['lat'] == 41.98
    assert ord_['lon'] == -87.9
    assert ord_['tzname'] == 'America/Chicago'


def test_mapea_codigo_igual_oaci_con_p_y_equivalencia_manual():
    aeropuertos = mapear_aeropuertos(['ORD', 'ANC', 'SJU'], estaciones_de_prueba())

    estacion_por_codigo = dict(zip(aeropuertos['codigo_bts'], aeropuertos['estacion_iem']))
    assert estacion_por_codigo == {'ANC': 'PANC', 'ORD': 'ORD', 'SJU': 'TJSJ'}


def test_codigo_sin_estacion_queda_nulo():
    aeropuertos = mapear_aeropuertos(['XYZ'], estaciones_de_prueba())

    assert aeropuertos['estacion_iem'].to_list() == [None]
    assert aeropuertos['tzname'].to_list() == [None]
```

- [ ] **Paso 2: Correr los tests y verificar que fallan**

Correr: `.venv/bin/python -m pytest tests/test_descargar_aeropuertos.py -v`
Esperado: FAIL con `ModuleNotFoundError`.

- [ ] **Paso 3: Escribir `src/descargar_aeropuertos.py`**

```python
"""Tabla de aeropuertos del BTS con su estación meteorológica de IEM y su zona horaria."""
import time

import polars as pl
import requests

from config import DIR_BTS_PARQUET, RUTA_AEROPUERTOS

URL_RED_IEM = 'https://mesonet.agron.iastate.edu/geojson/network/{red}.geojson'
ESTADOS_Y_TERRITORIOS = [
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY',
    'LA', 'ME', 'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM', 'NY', 'NC', 'ND',
    'OH', 'OK', 'OR', 'PA', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY',
    'PR', 'VI', 'GU',
]
# En Puerto Rico e Islas Vírgenes el código OACI no se deriva del IATA (verificado en IEM el 2026-12-13).
EQUIVALENCIAS_MANUALES = {'SJU': 'TJSJ', 'BQN': 'TJBQ', 'PSE': 'TJPS', 'STT': 'TIST', 'STX': 'TISX'}
PAUSA_ENTRE_PEDIDOS = 1  # segundos


def estaciones_de_la_red(geojson: dict, red: str) -> list[dict]:
    estaciones = []
    for feature in geojson['features']:
        lon, lat = feature['geometry']['coordinates']
        estaciones.append({
            'estacion': feature['id'],
            'nombre': feature['properties'].get('sname'),
            'lat': lat,
            'lon': lon,
            'tzname': feature['properties'].get('tzname'),
            'red': red,
        })
    return estaciones


def descargar_estaciones_iem() -> pl.DataFrame:
    estaciones = []
    with requests.Session() as sesion:
        for estado in ESTADOS_Y_TERRITORIOS:
            red = f'{estado}_ASOS'
            respuesta = sesion.get(URL_RED_IEM.format(red=red), timeout=60)
            respuesta.raise_for_status()
            estaciones.extend(estaciones_de_la_red(respuesta.json(), red))
            time.sleep(PAUSA_ENTRE_PEDIDOS)
    return pl.DataFrame(estaciones)


def candidatos_de_estacion(codigo_bts: str) -> list[str]:
    """Ids posibles en IEM, en orden de preferencia: equivalencia manual, igual, con K, con P."""
    candidatos = [codigo_bts, f'K{codigo_bts}', f'P{codigo_bts}']
    if codigo_bts in EQUIVALENCIAS_MANUALES:
        candidatos.insert(0, EQUIVALENCIAS_MANUALES[codigo_bts])
    return candidatos


def buscar_estacion(codigo_bts: str, estaciones_por_id: dict[str, dict]) -> dict | None:
    for candidato in candidatos_de_estacion(codigo_bts):
        if candidato in estaciones_por_id:
            return estaciones_por_id[candidato]
    return None


def mapear_aeropuertos(codigos_bts: list[str], estaciones: pl.DataFrame) -> pl.DataFrame:
    estaciones_por_id = {fila['estacion']: fila for fila in estaciones.to_dicts()}
    filas = []
    for codigo in sorted(codigos_bts):
        estacion = buscar_estacion(codigo, estaciones_por_id) or {}
        filas.append({
            'codigo_bts': codigo,
            'estacion_iem': estacion.get('estacion'),
            'nombre': estacion.get('nombre'),
            'lat': estacion.get('lat'),
            'lon': estacion.get('lon'),
            'tzname': estacion.get('tzname'),
        })
    esquema = {
        'codigo_bts': pl.Utf8, 'estacion_iem': pl.Utf8, 'nombre': pl.Utf8,
        'lat': pl.Float64, 'lon': pl.Float64, 'tzname': pl.Utf8,
    }
    return pl.DataFrame(filas, schema=esquema)


def codigos_bts_presentes() -> list[str]:
    vuelos = pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
    origenes = vuelos.select(pl.col('Origin').alias('codigo'))
    destinos = vuelos.select(pl.col('Dest').alias('codigo'))
    return pl.concat([origenes, destinos]).unique().collect()['codigo'].to_list()


def main() -> None:
    aeropuertos = mapear_aeropuertos(codigos_bts_presentes(), descargar_estaciones_iem())
    aeropuertos.write_parquet(RUTA_AEROPUERTOS)
    sin_estacion = aeropuertos.filter(pl.col('estacion_iem').is_null())['codigo_bts'].to_list()
    print(f'{aeropuertos.height} aeropuertos; sin estación IEM: {sin_estacion}')


if __name__ == '__main__':
    main()
```

- [ ] **Paso 4: Correr los tests y verificar que pasan**

Correr: `.venv/bin/python -m pytest tests/test_descargar_aeropuertos.py -v`
Esperado: 3 PASS.

- [ ] **Paso 5: Correr con datos reales**

Primero con los meses que ya haya (como mínimo 2026-09). Se vuelve a correr cuando termine la descarga del BTS, para incluir aeropuertos que solo aparecen en otros meses.
Correr: `.venv/bin/python src/descargar_aeropuertos.py`
Esperado: unos 350 aeropuertos y una lista corta sin estación (por ejemplo, SPN). Si algún aeropuerto de los 30 principales queda sin estación, se agrega a `EQUIVALENCIAS_MANUALES` y se repite.

---

### Tarea 6: Clima horario (METAR de IEM)

**Archivos:**
- Crear: `src/descargar_clima.py`
- Test: `tests/test_descargar_clima.py`

**Interfaces:**
- Consume: `config.RUTA_AEROPUERTOS` (columna `estacion_iem`), `config.DIR_CLIMA_CSV`, `config.RUTA_CLIMA` y `config.PRIMER_DIA_FUERA_DEL_PERIODO`.
- Produce: `data/processed/clima_metar.parquet`, con columnas `estacion`, `momento_utc` (Datetime UTC), `tmpf`, `dwpf`, `sknt`, `drct`, `gust`, `vsby`, `skyl1`, `skyl2`, `skyl3` (Float32), `p01i` (Float32; la traza vale 0,0001), `skyc1`, `skyc2`, `skyc3` y `wxcodes` (texto). Funciones: `rango_del_anio(anio) -> tuple[date, date]` y `parsear_metar(texto_csv: str) -> pl.DataFrame`.

Verificado el 2026-12-13: `asos.py` con `station=ORD`, `tz=Etc/UTC`, `format=onlycomma`, `missing=M` y `trace=T` devuelve un CSV cuyo encabezado empieza con `station,valid`, con `valid` como `2026-09-01 00:51`.

- [ ] **Paso 1: Escribir los tests**

`tests/test_descargar_clima.py`:
```python
from datetime import date, datetime, timezone

import pytest

from descargar_clima import parsear_metar, rango_del_anio

CSV_DE_PRUEBA = (
    'station,valid,tmpf,dwpf,sknt,drct,gust,vsby,skyc1,skyl1,skyc2,skyl2,skyc3,skyl3,wxcodes,p01i\n'
    'ORD,2026-09-01 00:51,81.00,60.00,5.00,180.00,M,10.00,FEW,5000.00,M,M,M,M,M,0.00\n'
    'ORD,2026-09-01 01:51,80.00,61.00,22.00,200.00,35.00,1.50,OVC,800.00,M,M,M,M,+TSRA,T\n'
    'ORD,2026-09-01 01:51,80.00,61.00,22.00,200.00,35.00,1.50,OVC,800.00,M,M,M,M,+TSRA,T\n'
)


def test_rango_de_2022_arranca_un_dia_antes():
    assert rango_del_anio(2022) == (date(2021, 12, 31), date(2023, 1, 1))


def test_rango_de_2026_termina_con_el_periodo():
    assert rango_del_anio(2026) == (date(2026, 1, 1), date(2026, 10, 1))


def test_parsea_faltantes_traza_y_hora_utc():
    metar = parsear_metar(CSV_DE_PRUEBA)

    assert metar.height == 2  # el duplicado se descarta
    assert metar['momento_utc'][0] == datetime(2026, 9, 1, 0, 51, tzinfo=timezone.utc)
    assert metar['gust'].to_list() == [None, 35.0]
    assert metar['p01i'].to_list()[1] == pytest.approx(0.0001)  # Float32 no representa 0,0001 exacto
    assert metar['wxcodes'].to_list() == [None, '+TSRA']
```

- [ ] **Paso 2: Correr los tests y verificar que fallan**

Correr: `.venv/bin/python -m pytest tests/test_descargar_clima.py -v`
Esperado: FAIL con `ModuleNotFoundError`.

- [ ] **Paso 3: Escribir `src/descargar_clima.py`**

```python
"""Descarga el METAR horario de IEM por estación y año, y lo consolida en un parquet."""
import io
import time
from datetime import date
from pathlib import Path

import polars as pl
import requests

from config import DIR_CLIMA_CSV, PRIMER_DIA_FUERA_DEL_PERIODO, RUTA_AEROPUERTOS, RUTA_CLIMA

URL_ASOS = 'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py'
VARIABLES_METAR = [
    'tmpf', 'dwpf', 'sknt', 'drct', 'gust', 'vsby',
    'skyc1', 'skyl1', 'skyc2', 'skyl2', 'skyc3', 'skyl3', 'wxcodes', 'p01i',
]
VARIABLES_NUMERICAS = ['tmpf', 'dwpf', 'sknt', 'drct', 'gust', 'vsby', 'skyl1', 'skyl2', 'skyl3']
ANIOS = [2022, 2023, 2024, 2025, 2026]
PAUSA_ENTRE_PEDIDOS = 1  # segundos: IEM pide no saturar el servicio
ESPERAS_ENTRE_REINTENTOS = [10, 60, 300]
# La traza ("T") es precipitación por debajo de 0,01 pulgadas: se codifica como 0,0001.
VALOR_TRAZA = '0.0001'


def rango_del_anio(anio: int) -> tuple[date, date]:
    """Inicio y fin (exclusivo) del pedido de un año."""
    # Un día antes del período, para tener el METAR previo a los vuelos del 1 de enero de 2022.
    inicio = date(2021, 12, 31) if anio == 2022 else date(anio, 1, 1)
    fin = min(date(anio + 1, 1, 1), PRIMER_DIA_FUERA_DEL_PERIODO)
    return inicio, fin


def parametros_del_pedido(estacion: str, anio: int) -> list[tuple[str, str]]:
    inicio, fin = rango_del_anio(anio)
    parametros = [('station', estacion)]
    for variable in VARIABLES_METAR:
        parametros.append(('data', variable))
    parametros += [
        ('year1', str(inicio.year)), ('month1', str(inicio.month)), ('day1', str(inicio.day)),
        ('year2', str(fin.year)), ('month2', str(fin.month)), ('day2', str(fin.day)),
        ('tz', 'Etc/UTC'), ('format', 'onlycomma'), ('latlon', 'no'),
        ('missing', 'M'), ('trace', 'T'), ('direct', 'no'),
        # 3 = METAR de rutina, 4 = SPECI (reportes especiales cuando el tiempo cambia rápido).
        ('report_type', '3'), ('report_type', '4'),
    ]
    return parametros


def descargar_estacion_anio(estacion: str, anio: int, sesion: requests.Session) -> Path:
    destino = DIR_CLIMA_CSV / f'{estacion}_{anio}.csv'
    if destino.exists():
        return destino
    respuesta = sesion.get(URL_ASOS, params=parametros_del_pedido(estacion, anio), timeout=300)
    respuesta.raise_for_status()
    if not respuesta.text.startswith('station,valid'):
        raise ValueError(f'IEM devolvió algo inesperado para {estacion} {anio}: {respuesta.text[:200]}')
    temporal = destino.with_suffix('.csv.part')
    temporal.write_text(respuesta.text)
    temporal.rename(destino)
    return destino


def descargar_con_reintentos(estacion: str, anio: int, sesion: requests.Session) -> None:
    for espera in ESPERAS_ENTRE_REINTENTOS:
        try:
            descargar_estacion_anio(estacion, anio, sesion)
            return
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as error:
            print(f'{estacion} {anio}: falló ({type(error).__name__}); espero {espera} s', flush=True)
            time.sleep(espera)
    print(f'{estacion} {anio}: FALLÓ, se agotaron los reintentos', flush=True)


def parsear_metar(texto_csv: str) -> pl.DataFrame:
    crudo = pl.read_csv(io.StringIO(texto_csv), infer_schema=False, null_values=['M'])
    precipitacion = pl.when(pl.col('p01i') == 'T').then(pl.lit(VALOR_TRAZA)).otherwise(pl.col('p01i'))
    metar = crudo.select(
        pl.col('station').alias('estacion'),
        pl.col('valid').str.to_datetime('%Y-%m-%d %H:%M', time_zone='UTC').alias('momento_utc'),
        *[pl.col(variable).cast(pl.Float32) for variable in VARIABLES_NUMERICAS],
        precipitacion.cast(pl.Float32).alias('p01i'),
        'skyc1', 'skyc2', 'skyc3', 'wxcodes',
    )
    # Puede haber dos reportes en el mismo minuto (METAR y SPECI): queda el último.
    return metar.unique(subset=['estacion', 'momento_utc'], keep='last', maintain_order=True)


def consolidar_csv() -> pl.DataFrame:
    tablas = [parsear_metar(ruta.read_text()) for ruta in sorted(DIR_CLIMA_CSV.glob('*.csv'))]
    # Los archivos de años contiguos pueden compartir el reporte de la medianoche del 1 de enero.
    clima = pl.concat(tablas).unique(subset=['estacion', 'momento_utc'], keep='last')
    return clima.sort(['estacion', 'momento_utc'])


def main() -> None:
    DIR_CLIMA_CSV.mkdir(parents=True, exist_ok=True)
    estaciones = pl.read_parquet(RUTA_AEROPUERTOS)['estacion_iem'].drop_nulls().unique().sort().to_list()
    with requests.Session() as sesion:
        for estacion in estaciones:
            for anio in ANIOS:
                descargar_con_reintentos(estacion, anio, sesion)
                time.sleep(PAUSA_ENTRE_PEDIDOS)
            print(f'{estacion}: listo', flush=True)
    clima = consolidar_csv()
    clima.write_parquet(RUTA_CLIMA, compression='zstd')
    print(f'{clima.height:,} reportes de {clima["estacion"].n_unique()} estaciones')


if __name__ == '__main__':
    main()
```

- [ ] **Paso 4: Correr los tests y verificar que pasan**

Correr: `.venv/bin/python -m pytest tests/test_descargar_clima.py -v`
Esperado: 3 PASS.

- [ ] **Paso 5: Lanzar la descarga en segundo plano**

Requiere `aeropuertos.parquet` (tarea 5). Son unas 350 estaciones × 5 años, alrededor de 1.750 pedidos secuenciales.
```bash
nohup .venv/bin/python src/descargar_clima.py > data/raw/clima/descarga.log 2>&1 &
```
Esperado: una línea `XXX: listo` por estación y al final `N reportes de M estaciones`. Si se corta, se relanza: saltea los CSV que ya existen.

---

### Tarea 7: Los 30 aeropuertos de origen del recorte

**Archivos:**
- Crear: `src/seleccionar_aeropuertos.py`
- Test: `tests/test_seleccionar_aeropuertos.py`

**Interfaces:**
- Consume: `config.DIR_BTS_PARQUET`, `config.ANIOS_SELECCION_AEROPUERTOS`, `config.CANTIDAD_AEROPUERTOS` y `config.RUTA_AEROPUERTOS_PRINCIPALES`.
- Produce: `seleccionar_aeropuertos_principales(vuelos: pl.LazyFrame, anios: list[int], cantidad: int) -> pl.DataFrame`, con columnas `Origin` y `salidas_programadas`. Archivo: `data/processed/aeropuertos_principales.csv`.

- [ ] **Paso 1: Escribir el test**

`tests/test_seleccionar_aeropuertos.py`:
```python
from datetime import date

import polars as pl

from seleccionar_aeropuertos import seleccionar_aeropuertos_principales


def test_cuenta_solo_los_anios_de_seleccion_e_incluye_cancelados():
    vuelos = pl.LazyFrame({
        'FlightDate': [date(2022, 1, 1), date(2022, 1, 1), date(2023, 5, 1), date(2025, 1, 1), date(2025, 1, 1), date(2025, 1, 1)],
        'Origin': ['ORD', 'ATL', 'ATL', 'DEN', 'DEN', 'DEN'],
        'Cancelled': [0, 1, 0, 0, 0, 0],
    })

    principales = seleccionar_aeropuertos_principales(vuelos, anios=[2022, 2023, 2024], cantidad=2)

    # DEN tiene más vuelos, pero solo en 2025, que no cuenta para la selección.
    assert principales['Origin'].to_list() == ['ATL', 'ORD']
    assert principales['salidas_programadas'].to_list() == [2, 1]
```

- [ ] **Paso 2: Correr el test y verificar que falla**

Correr: `.venv/bin/python -m pytest tests/test_seleccionar_aeropuertos.py -v`
Esperado: FAIL con `ModuleNotFoundError`.

- [ ] **Paso 3: Escribir `src/seleccionar_aeropuertos.py`**

```python
"""Elige los aeropuertos de origen con más salidas programadas en los años de entrenamiento."""
import polars as pl

from config import ANIOS_SELECCION_AEROPUERTOS, CANTIDAD_AEROPUERTOS, DIR_BTS_PARQUET, RUTA_AEROPUERTOS_PRINCIPALES


def seleccionar_aeropuertos_principales(vuelos: pl.LazyFrame, anios: list[int], cantidad: int) -> pl.DataFrame:
    # Cuentan los cancelados: son salidas programadas, y el modelo C también los predice.
    return (
        vuelos.filter(pl.col('FlightDate').dt.year().is_in(anios))
        .group_by('Origin')
        .agg(pl.len().alias('salidas_programadas'))
        .sort(['salidas_programadas', 'Origin'], descending=[True, False])
        .head(cantidad)
        .collect()
    )


def main() -> None:
    vuelos = pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
    principales = seleccionar_aeropuertos_principales(vuelos, ANIOS_SELECCION_AEROPUERTOS, CANTIDAD_AEROPUERTOS)
    principales.write_csv(RUTA_AEROPUERTOS_PRINCIPALES)
    print(principales)


if __name__ == '__main__':
    main()
```

- [ ] **Paso 4: Correr el test y verificar que pasa**

Correr: `.venv/bin/python -m pytest tests/test_seleccionar_aeropuertos.py -v`
Esperado: PASS.

- [ ] **Paso 5: Correr con datos reales (solo cuando estén los 36 meses de 2022–2024)**

Correr: `.venv/bin/python src/seleccionar_aeropuertos.py`
Esperado: 30 filas, con ATL, DFW, DEN y ORD entre las primeras.

---

### Tarea 8: Reporte de verificación y actualización de ESTADO.md

**Archivos:**
- Crear: `src/verificar_adquisicion.py`
- Test: `tests/test_verificar_adquisicion.py`
- Modificar: `ESTADO.md` (§2 Estado actual, §4 Hechos verificados y §6 Próximos pasos)

**Interfaces:**
- Consume: todo lo producido en las tareas 3 a 7, más `descargar_bts.meses_del_periodo` y `convertir_bts.ruta_parquet_del_mes`.
- Produce: `reports/adquisicion_datos.md`. Funciones: `meses_faltantes(esperados, presentes) -> list[tuple[int, int]]` y `porcentaje_en_registro(matriculas: pl.Series, aviones: pl.DataFrame) -> float`.

- [ ] **Paso 1: Escribir los tests**

`tests/test_verificar_adquisicion.py`:
```python
import polars as pl

from verificar_adquisicion import meses_faltantes, porcentaje_en_registro


def test_meses_faltantes():
    esperados = [(2022, 1), (2022, 2), (2022, 3)]

    assert meses_faltantes(esperados, presentes={(2022, 1), (2022, 3)}) == [(2022, 2)]


def test_porcentaje_en_registro_ignora_nulos():
    matriculas = pl.Series(['N100', 'N200', 'N999', None])
    aviones = pl.DataFrame({'matricula': ['N100', 'N200']})

    assert porcentaje_en_registro(matriculas, aviones) == 2 / 3
```

- [ ] **Paso 2: Correr los tests y verificar que fallan**

Correr: `.venv/bin/python -m pytest tests/test_verificar_adquisicion.py -v`
Esperado: FAIL con `ModuleNotFoundError`.

- [ ] **Paso 3: Escribir `src/verificar_adquisicion.py`**

```python
"""Verifica que la adquisición de datos esté completa y escribe un reporte en markdown."""
from datetime import date

import polars as pl

from config import (
    DIR_BTS_PARQUET, PRIMER_DIA_FUERA_DEL_PERIODO, PRIMER_MES, REPORTS, RUTA_AEROPUERTOS,
    RUTA_AEROPUERTOS_PRINCIPALES, RUTA_AVIONES, RUTA_CLIMA, ULTIMO_MES,
)
from convertir_bts import ruta_parquet_del_mes
from descargar_bts import meses_del_periodo

RUTA_REPORTE = REPORTS / 'adquisicion_datos.md'
# Una estación con menos del 80% de las horas del período tiene un hueco que hay que mirar.
COBERTURA_MINIMA_CLIMA = 0.8


def meses_faltantes(esperados: list[tuple[int, int]], presentes: set[tuple[int, int]]) -> list[tuple[int, int]]:
    return [mes for mes in esperados if mes not in presentes]


def porcentaje_en_registro(matriculas: pl.Series, aviones: pl.DataFrame) -> float:
    unicas = matriculas.drop_nulls().unique()
    encontradas = unicas.is_in(aviones['matricula'])
    return encontradas.sum() / unicas.len()


def seccion_bts() -> list[str]:
    esperados = meses_del_periodo(PRIMER_MES, ULTIMO_MES)
    presentes = {mes for mes in esperados if ruta_parquet_del_mes(*mes).exists()}
    resumen = (
        pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet')
        .group_by(pl.col('FlightDate').dt.year().alias('anio'))
        .agg(
            pl.len().alias('vuelos'),
            pl.col('Cancelled').mean().alias('tasa_cancelados'),
            (pl.col('DepDelay') >= 15).mean().alias('tasa_demora_15'),
            pl.col('Tail_Number').is_null().mean().alias('sin_matricula'),
        )
        .sort('anio')
        .collect()
    )
    lineas = ['## Vuelos (BTS)', '', f'Meses presentes: {len(presentes)} de {len(esperados)}.']
    lineas.append(f'Meses faltantes: {meses_faltantes(esperados, presentes) or "ninguno"}.')
    lineas += ['', '| Año | Vuelos | % cancelados | % demora ≥ 15 | % sin matrícula |', '|---|---|---|---|---|']
    for fila in resumen.iter_rows(named=True):
        lineas.append(
            f"| {fila['anio']} | {fila['vuelos']:,} | {fila['tasa_cancelados']:.2%} "
            f"| {fila['tasa_demora_15']:.2%} | {fila['sin_matricula']:.2%} |"
        )
    return lineas


def seccion_aeropuertos() -> list[str]:
    aeropuertos = pl.read_parquet(RUTA_AEROPUERTOS)
    principales = pl.read_csv(RUTA_AEROPUERTOS_PRINCIPALES)['Origin'].to_list()
    sin_estacion = aeropuertos.filter(pl.col('estacion_iem').is_null())['codigo_bts'].to_list()
    principales_sin_estacion = [codigo for codigo in principales if codigo in sin_estacion]
    return [
        '## Aeropuertos', '',
        f'Aeropuertos en el BTS: {aeropuertos.height}. Sin estación IEM: {len(sin_estacion)} ({sin_estacion}).',
        f'De los 30 principales sin estación: {principales_sin_estacion or "ninguno"}.',
        f'Los 30 principales: {", ".join(principales)}.',
    ]


def seccion_clima() -> list[str]:
    clima = pl.scan_parquet(RUTA_CLIMA)
    primer_dia = date(PRIMER_MES[0], PRIMER_MES[1], 1)
    horas_del_periodo = (PRIMER_DIA_FUERA_DEL_PERIODO - primer_dia).days * 24
    cobertura = (
        clima.group_by('estacion')
        .agg(pl.col('momento_utc').dt.truncate('1h').n_unique().alias('horas_con_reporte'))
        .with_columns((pl.col('horas_con_reporte') / horas_del_periodo).alias('cobertura'))
        .collect()
    )
    bajas = cobertura.filter(pl.col('cobertura') < COBERTURA_MINIMA_CLIMA).sort('cobertura')
    return [
        '## Clima (METAR de IEM)', '',
        f'Estaciones con datos: {cobertura.height}. Cobertura horaria mediana: {cobertura["cobertura"].median():.1%}.',
        f'Estaciones por debajo del {COBERTURA_MINIMA_CLIMA:.0%}: {bajas["estacion"].to_list() or "ninguna"}.',
    ]


def seccion_aviones() -> list[str]:
    aviones = pl.read_parquet(RUTA_AVIONES)
    matriculas = pl.scan_parquet(DIR_BTS_PARQUET / '*.parquet').select('Tail_Number').unique().collect()['Tail_Number']
    return [
        '## Aviones (registro FAA)', '',
        f'Matrículas en el registro: {aviones.height:,}. Sin año de fabricación: {aviones["anio_fabricacion"].is_null().sum():,}.',
        f'Matrículas del BTS encontradas en el registro: {porcentaje_en_registro(matriculas, aviones):.1%}.',
    ]


def main() -> None:
    lineas = ['# Adquisición de datos — verificación', '']
    for seccion in (seccion_bts, seccion_aeropuertos, seccion_clima, seccion_aviones):
        lineas += seccion() + ['']
    RUTA_REPORTE.write_text('\n'.join(lineas), encoding='utf-8')
    print('\n'.join(lineas))


if __name__ == '__main__':
    main()
```

- [ ] **Paso 4: Correr los tests y verificar que pasan**

Correr: `.venv/bin/python -m pytest tests/test_verificar_adquisicion.py -v`
Esperado: 2 PASS.

- [ ] **Paso 5: Correr toda la suite**

Correr: `.venv/bin/python -m pytest -v`
Esperado: 24 PASS (1 + 3 + 7 + 4 + 3 + 3 + 1 + 2).

- [ ] **Paso 6: Generar el reporte (cuando terminen las descargas del BTS y del clima)**

Correr, en orden:
```bash
.venv/bin/python src/descargar_aeropuertos.py
.venv/bin/python src/seleccionar_aeropuertos.py
.venv/bin/python src/verificar_adquisicion.py
```
Esperado: `reports/adquisicion_datos.md` con 57 de 57 meses, ninguno de los 30 principales sin estación, cobertura mediana de clima por encima del 90% y más del 95% de las matrículas del BTS encontradas en el registro. Lo que no se cumpla se anota en `ESTADO.md` como hallazgo.

- [ ] **Paso 7: Actualizar `ESTADO.md`**

En §2 marcar como ✅ las descargas y anotar dónde quedó cada archivo. En §4 agregar las cifras del reporte. En §6, que el próximo paso es el plan de la fase 2 (features con corte a 2 horas y tests anti-*leakage*).

---

### Tarea 9 (en paralelo, sin código): investigar el archivo histórico de avisos de la FAA

**Archivos:**
- Crear: `reports/fuente_avisos_faa.md`

- [ ] **Paso 1: Pedirle a Gemini la investigación**

```bash
~/.local/bin/agy -p "Investigate whether the FAA ATCSCC advisory database (https://www.fly.faa.gov/adv/advADB) or any other public FAA source provides HISTORICAL Ground Delay Program and Ground Stop records for US airports covering 2022-01 to 2026-09, with start/end times. Report: exact URLs, query parameters or download format, date coverage you could confirm by actually fetching a 2022 example, rate limits or terms of use, and whether issuance time is recorded (needed to know if a program was announced before a given moment). Say clearly what you verified by fetching versus what you inferred. Answer in under 400 words." --print-timeout 600s > reports/fuente_avisos_faa.md
```
Esperado: un reporte con URLs verificadas o con la conclusión de que no hay datos históricos utilizables.

- [ ] **Paso 2: Verificar lo que dice el reporte**

Abrir una URL de ejemplo de 2022 que dé el reporte y confirmar que trae un aviso con hora de emisión. Registrar en `ESTADO.md` si el bloque 7 (avisos FAA) sigue en pie o se descarta.
