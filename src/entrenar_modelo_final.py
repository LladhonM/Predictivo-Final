"""Entrena y guarda los modelos finales con 2022–2025, según models/config_final.json.

Cada entrada del archivo de configuración define un modelo: su target (C: cancelación; D: demora dado que sale),
el algoritmo, los bloques de features y el tamaño de la muestra. Para TabPFN, "entrenar" es elegir y guardar el
contexto: la API lo vuelve a recibir al predecir (las predicciones son deterministas).
Uso: .venv/bin/python src/entrenar_modelo_final.py
"""
import json

import joblib

from config import RAIZ
from modelado import (
    ANIOS_FINAL, OBJETIVOS, agregar_tasas_fuera_de_pliegue, cargar, columnas_de, entrenar, tablas_de_tasas,
)

DIR_MODELOS = RAIZ / 'models'
RUTA_CONFIGURACION = DIR_MODELOS / 'config_final.json'


def entrenar_modelo(configuracion: dict) -> dict:
    objetivo = OBJETIVOS[configuracion['objetivo']]
    entrenamiento = cargar(ANIOS_FINAL, objetivo, configuracion['tamanio_entrenamiento'])
    entrenamiento = agregar_tasas_fuera_de_pliegue(entrenamiento, ANIOS_FINAL, objetivo)
    artefacto = entrenar(
        configuracion['algoritmo'], entrenamiento, columnas_de(configuracion['bloques']), objetivo,
        configuracion.get('parametros'),
    )
    # Las tasas históricas para aplicar el modelo salen de todos los vuelos de entrenamiento.
    artefacto['tablas_tasas'], artefacto['media_tasas'] = tablas_de_tasas(ANIOS_FINAL, objetivo)
    artefacto['configuracion'] = configuracion
    artefacto['n_entrenamiento'] = entrenamiento.height
    return artefacto


def main() -> None:
    configuraciones = json.loads(RUTA_CONFIGURACION.read_text(encoding='utf-8'))
    for nombre, configuracion in configuraciones['modelos'].items():
        artefacto = entrenar_modelo(configuracion)
        joblib.dump(artefacto, DIR_MODELOS / f'modelo_{nombre}.joblib')
        print(f"{nombre}: {configuracion['algoritmo']} con {artefacto['n_entrenamiento']:,} vuelos", flush=True)


if __name__ == '__main__':
    main()
