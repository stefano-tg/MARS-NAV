# Jezero · Orientación de Perseverance y relieve CTX

**Bitácora técnica del 28 de diciembre de 2026.** En 551 posiciones, CTX de 20 m reduce el error absoluto medio de los tres ángulos frente a la superficie suavizada de V9. En las 48 posiciones con pendiente CTX de 20 m superior a 15°, el resultado depende del ángulo. **Se conserva el umbral experimental y se descarta usarlo como garantía de seguridad.** El cálculo es externo al planificador.

[Tabla por posición](attitude.csv) · [Métricas y controles](attitude.json) · [Cálculo](../../scripts/ctx_attitude.py) · [Figura](../../scripts/plot_ctx_attitude.py) · [Pruebas](../../tests/test_ctx_attitude.py) · [Ensayo direccional](DIRECTION.md) · [Rejillas de C4](CTX_SCALE.md)

## Qué se comparó

La pregunta es cuánto se parece la orientación del chasis en una posición final a la de un plano tangente al relieve local, **dado el rumbo que publicó la misión**. Se compara una aproximación del terreno con una estimación de orientación del rover. Se desconocen el apoyo de cada rueda, la suspensión, el microrrelieve y los máximos entre posiciones. El rumbo observado es una entrada. El experimento tampoco mide la capacidad de A* de elegir una ruta segura.

1. Se conservaron los 557 puntos de [MMGIS de NASA/JPL](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_waypoints.json) hasta el sol 2072 y su correspondencia con las [líneas de llegada](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_traverse.json). Se verificaron filas y columnas contra [C4](waypoints.csv). Para muestrear CTX se usó la posición localizada. La distancia entre las coordenadas de telemetría sin corregir y las localizadas tuvo mediana de 39,99 m y máximo de 64,41 m. Es una diferencia entre productos, sin referencia externa de precisión.
2. Del [archivo PDS PLACES](https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/data_localizations/) se usaron `telemetry.csv` y `best_interp.csv` v17.0. Se verificaron ambos y sus etiquetas XML contra el [manifiesto PDS](https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/urn-nasa-pds-mars2020_rover_places.md5). El [SIS de PLACES](https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/document/Mars2020_Rover_PLACES_PDS_SIS.pdf), apartados 2.2.3 y 5.1.1.1, explica los contadores de movimiento y recomienda usar el mayor índice de pose por Site/Drive en telemetría.
3. Se seleccionó el marco ROVER y la mayor pose numérica para cada par Site/Drive. Se exigieron el mismo sol e índices Drive y Pose pares, con pose conocida. Quedaron 551 coincidencias en 89 sitios. Se excluyó el sol 13 por diferencia de sol y los soles 2009, 2022, 2060, 2063 y 2072 por ausencia del par en esa versión. Se conservan en el CSV con estado `excluded`. La coincidencia por contadores y sol no demuestra simultaneidad exacta.
4. Se reordenó el cuaternión a (x, y, z, escalar) y se convirtió a ángulos intrínsecos ZYX en ejes norte, este y abajo. La discrepancia máxima frente a los campos redondeados del PDS fue inferior a 0,0005°. Según el SIS, pp. 35–36, el rumbo ψ crece desde el norte hacia el este, el cabeceo positivo eleva la parte delantera y el balanceo positivo eleva el lado izquierdo. La inclinación total se deriva de acos(R₃₃). Las diferencias de rumbo se redujeron al intervalo [−180°, 180°).
5. Como control, la discrepancia máxima de rumbo con MMGIS fue 0,00954° para la mayor pose. En los 463 pares de `best_interp.csv` superó 10° en los soles 427, 759 y 932. En el sol 759, la vista interpolada da −120,156° y la pose 6 de telemetría da +41,940°. Se conservó el control por separado. Los productos de la misma misión pueden compartir información.

## Cálculo y unidades

Para el gradiente de elevación (E, N) en metros por metro se respetó que las filas crecen hacia el sur. La pendiente hacia delante es f = E sen ψ + N cos ψ. Hacia la izquierda es l = −E cos ψ + N sen ψ. Se evalúan las funciones trigonométricas en radianes y se presentan los resultados en grados.

- Cabeceo p = atan(f).
- Balanceo b = atan(l cos p). El factor cos p corrige la rotación previa de cabeceo en la secuencia ZYX.
- Inclinación total t = atan(√(E² + N²)). Se verifica cos t = cos p cos b. El rumbo cambia las componentes y conserva t.
- Para comparar la orientación completa del plano se mide el ángulo entre la normal descendente (N, E, 1) normalizada y el eje descendente del chasis obtenido del cuaternión. Se usa atan2 de la norma del producto vectorial y el producto escalar. Dos planos con igual inclinación pueden caer hacia lados opuestos.

## Resultados emparejados

Cada posición pesa lo mismo. Para el error e = modelo − PDS se informan MAE = media de |e|, RMSE = raíz de la media de e² y sesgo = media de e. Los tres se expresan en grados. La correlación de Pearson r es adimensional y puede ser alta aun con errores grandes. La primera superficie usa el suavizado de elevación de V9 con σ de una celda. Las otras dos carecen de ese filtro.

| Superficie | Ángulo | MAE (°) | RMSE (°) | Sesgo (°) | r |
|---|---|---:|---:|---:|---:|
| 100 m V9 | Cabeceo | 2,778 | 3,946 | −0,850 | 0,821 |
| 100 m V9 | Balanceo | 2,779 | 3,895 | −0,108 | 0,752 |
| 100 m V9 | Inclinación | 2,818 | 3,856 | −1,852 | 0,779 |
| 100 m sin filtro | Cabeceo | 2,655 | 3,812 | −0,653 | 0,833 |
| 100 m sin filtro | Balanceo | 2,657 | 3,770 | −0,117 | 0,776 |
| 100 m sin filtro | Inclinación | 2,506 | 3,493 | −1,257 | 0,802 |
| 20 m | Cabeceo | 2,577 | 3,683 | −0,530 | 0,846 |
| 20 m | Balanceo | 2,477 | 3,555 | +0,039 | 0,810 |
| 20 m | Inclinación | 2,371 | 3,379 | −0,726 | 0,800 |

El MAE de inclinación disminuye 0,447° de V9 a 20 m. La mayor parte de esa diferencia ya aparece al retirar el filtro de 100 m. Una referencia plana arroja MAE de 7,604° de inclinación y correlación indefinida.

### Qué pasa en pendientes mayores de 15°

Se aplicó el mismo corte numérico a dos magnitudes distintas como descripción exploratoria. El umbral procede de MARS NAV. Carecemos de etiquetas de accidente, estabilidad o peligro real.

| Pendiente de terreno CTX 20 m | Chasis ≤ 15° | Chasis > 15° | Total |
|---|---:|---:|---:|
| ≤ 15° | 482 | 21 | 503 |
| > 15° | 18 | 30 | 48 |
| Total | 500 | 51 | 551 |

En las 48 posiciones seleccionadas por el propio CTX de 20 m, el MAE de cabeceo, balanceo e inclinación es 3,730°, 3,273° y 2,308°. A 100 m sin filtro es 3,441°, 3,602° y 2,147°. Solo el balanceo mejora con 20 m en este subconjunto. La selección condiciona el resultado y limita la generalización.

**Sol 1454, Site/Drive 71_56, pose 166.** CTX a 20 m estima cabeceo −14,20°, balanceo +8,14° e inclinación 16,32°. PLACES da +1,51°, −17,15° y 17,21°. La inclinación difiere en apenas 0,89° y las normales se separan 29,67°. Es la mayor separación de la muestra. La mediana es 3,07°, el percentil 95 es 10,31° y 31 posiciones superan 10°. Los datos disponibles no aíslan la causa del desacuerdo.

## Sensibilidad y límites

- Para 377 llegadas con 20 m completos de traza, la cuerda final difiere del rumbo del rover en más de 90° en 40 casos. Al sustituir la cuerda por el rumbo publicado en esos mismos casos elegibles, el MAE de cabeceo pasa de 3,612° a 2,341° y el de balanceo de 3,412° a 2,364°. El MAE de inclinación queda en 2,236° en ambas pruebas.
- Los puntos ocupan 403 celdas finas y 229 gruesas. Con peso total idéntico para cada celda gruesa, 100 m sin filtro obtiene un MAE de cabeceo de 2,310° frente a 2,341° a 20 m. Al omitir por turno cada uno de los 89 sitios, la diferencia de MAE entre 20 m y V9 suavizada se mantiene negativa en los tres ángulos. Son controles de sensibilidad sin supuestos de independencia ni intervalos de confianza.
- Al desplazar el muestreo una celda de 20 m hacia cada punto cardinal, el MAE de inclinación varía entre 2,336° y 2,529°. Se mantiene el registro original. Corregir la escala este por latitud deja los tres MAE iguales al redondear a milésimas de grado. El JSON incluye los controles completos.

## Reproducción y revisión humana

Usar la rama `experimental/espace-2027` con archivos del repositorio en LF y conservar sin alteraciones las entradas del paquete privado `MARS_NAV_orientacion_datos.zip`. Extraer en `../datos` desde la raíz del repositorio. Para reconstruir las entradas, usar el [GeoTIFF USGS](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.tif) en CTX y los dos JSON de MMGIS y dos CSV de PLACES en nasa. Los enlaces vivos pueden cambiar. El programa comprueba los SHA-256 de las versiones utilizadas.

```sh
python -m pip install -r requirements-research.txt
python -m scripts.ctx_attitude ../datos/CTX/M20_JezeroCrater_CTXDEM_20m.tif ../datos/nasa ../salida
python -m scripts.plot_ctx_attitude ../salida ../orientacion.png
python -m unittest discover -s tests
```

Entorno probado con Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, rasterio 1.5.2 y pyproj 3.8. Los resultados JSON conservan la precisión de cálculo. El CSV redondea a seis decimales. Se reprodujeron CSV, JSON y PNG idénticos byte a byte desde el paquete extraído en el mismo entorno. Pasaron 55 pruebas, incluidas siete de este análisis.

**Asistencia de IA.** ChatGPT/Codex consultó fuentes, implementó el contraste, ejecutó pruebas y controles con Python, generó la figura y preparó este registro técnico. Se utilizó GitHub para versionar en la rama experimental. Sin modificación de V9, ajuste del planificador ni despliegue. **Pendiente de los autores** comprobar en el SIS las convenciones, contrastar manualmente los registros de los soles 759 y 1454, discutir el significado del umbral y decidir qué resultados comunicar. Esta bitácora no constituye texto de manuscrito ni aprobación humana.
