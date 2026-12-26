# C4 · Resolución, suavizado y rutas en Jezero

**Bitácora técnica del 26 de diciembre de 2026.** El 20 m aporta detalle topográfico, pero no resuelve el desacuerdo con la trayectoria de Perseverance. De 32 posiciones finales restringidas por la rejilla V9, 30 siguen restringidas y otras 18 entran en esa clase. La cobertura regional del plan experimental respecto a la traza de JPL disminuye al recalcular a 20 m. El resultado local de Hawksbill Gap es distinto.

[Resultados y rutas](scale.json) · [557 posiciones y pendientes](waypoints.csv) · [Código](../../scripts/ctx_scale.py) · [Figuras](../../scripts/plot_ctx_scale.py) · [Contraste de partida](PERSEVERANCE.md)

## 1. Medir el mismo terreno

Se usó el [mosaico USGS de investigación CTX](https://astrogeology.usgs.gov/search/map/mars_2020_science_investigation_ctx_dem_mosaic), identificador PDS `urn:nasa:pds:mars2020_ctx_basemap_2021:data:m20_ctxdem_mosaic::1.0`. El [GeoTIFF](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.tif) tiene 90 345 300 bytes. La [etiqueta XML](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.xml) confirma latitud planetocéntrica, longitud este, esfera de radio 3 396 190 m, proyección equirectangular y paralelo estándar 18,4663°. Se verificaron CRS, extensión, resolución y coincidencia del remuestreo por promedio con el DEM de V9 dentro de 0,001 m. Las sumas SHA-256 de las entradas están en el JSON.

Se calculó el ángulo θ = atan(√((∂z/∂x)² + (∂z/∂y)²)) en grados. Elevación y distancias horizontales se expresan en metros. Se usaron diferencias centradas en el interior y unilaterales en el borde. El filtro gaussiano normalizado de V9 tiene σ = 1 celda. Suaviza la elevación antes de derivar el mapa de clases. El motor conserva las alturas sin filtrar para el gradiente de cada paso.

De 5 067 × 4 456 píxeles nativos, 13 977 carecen de elevación y 27 950 de pendiente utilizable al incluir los vecinos necesarios. Las dos rejillas de 1 014 × 892 tienen ángulo válido en todas sus celdas. El soporte común mide **9 020,2408 km² proyectados**. Cada celda gruesa se ponderó por su área de intersección con los píxeles finos válidos. Los tamaños reales de 99,910314 × 99,940828 m impiden suponer bloques exactos de 5 × 5. La suma de pesos reproduce los 22 550 602 píxeles nativos válidos.

| Rejilla | P50 | P90 | P95 | P99 | Máxima | Área >15° |
|---|---:|---:|---:|---:|---:|---:|
| 100 m, σ = 1 | 3,46° | 10,75° | 14,37° | 20,94° | 48,26° | 4,41 % |
| 100 m sin filtro | 3,93° | 12,05° | 16,02° | 23,68° | 76,05° | 5,99 % |
| 20 m sin filtro | 4,61° | 13,66° | 18,34° | 34,72° | 88,07° | 8,16 % |

El P95 es el menor ángulo que contiene el 95 % del área común acumulada. La reducción de P95 es de 2,32° al pasar de 20 a 100 m sin filtro y otros 1,65° al suavizar. El área restringida se reduce en 3,76 puntos porcentuales en conjunto, calculados antes de redondear. Revisar los máximos locales frente a bordes, huecos y uniones del mosaico antes de darles significado físico.

El campo `common_area` registra percentiles ponderados e histograma con intervalos [0°,1°], (1°,2°] y sucesivos hasta 90°. `all_valid` conserva los estadísticos previos con la máscara propia y la interpolación habitual de NumPy. Por eso el porcentaje suavizado anterior de 4,4033 % cambia a 4,4053 % sobre el área común.

## 2. Comparación por posición

Se aplicó a las mismas coordenadas de los 557 puntos finales [MMGIS del sol 2072](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_waypoints.json) la transformación inversa de cada rejilla. Todas las posiciones tienen pendiente válida. Una celda se considera restringida solo si θ > 15°. Los puntos se clasifican en la celda que los contiene, sin moverlos.

| De una rejilla a otra | Siguen restringidos | Salen | Entran | Ninguna restringe |
|---|---:|---:|---:|---:|
| 100 m suavizado → 100 m sin filtro | 32 | 0 | 14 | 511 |
| 100 m sin filtro → 20 m | 33 | 13 | 15 | 496 |
| 100 m suavizado → 20 m | 30 | 2 | 18 | 507 |

Los soles 1264 (59_330) y 1519 (74_1410) salen de la clase restringida, con 14,70° y 14,56° a 20 m. El sol 1478 (73_0) sigue bloqueado con 16,39°, 16,11° y 16,22° en orden de tabla regional. Las nueve celdas de su ventana nativa de 3 × 3 superan 15°. El itinerario por cuartiles propuesto en el ensayo anterior mantiene ese impedimento.

Las 32 posiciones de V9 ocupan 10 celdas, 12 de ellas en la misma celda (491,146). Las 48 restringidas a 20 m ocupan 31 celdas. Evitar inferencias de independencia. Las columnas `valid9` y `restricted9` cuentan las celdas válidas y restringidas de la ventana nativa centrada en el punto. En 10 de las 32 ventanas originales hay clases a ambos lados del umbral. Es una prueba de sensibilidad espacial. No estima el error de localización.

## 3. Mantener la línea fija

Se cortó cada segmento por los límites de píxel. Los porcentajes se ponderan por metros horizontales y los ángulos corresponden al terreno de las celdas. Se conservaron por separado las 556 líneas de la [traza JPL](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_traverse.json) sin unir huecos. Ninguna geometría fija atravesó píxeles sin pendiente. Los vectores `class_pct` siguen el orden sin datos, baja, moderada, alta, restringida.

| Geometría fija | Rejilla | P95 | Máxima | Alta | Restringida | Metros restringidos |
|---|---|---:|---:|---:|---:|---:|
| JPL, 45 144,13 m | 100 m suavizado | 14,28° | 17,92° | 15,74 % | 2,87 % | 1 293,41 |
| JPL | 100 m sin filtro | 14,49° | 21,68° | 16,75 % | 4,19 % | 1 889,44 |
| JPL | 20 m | 15,31° | 31,39° | 18,27 % | 5,88 % | 2 655,61 |
| Referencia V9 equilibrada, 4 732,01 m | 100 m suavizado | 7,63° | 8,18° | 0 % | 0 % | 0 |
| Referencia V9 | 100 m sin filtro | 8,67° | 9,91° | 0 % | 0 % | 0 |
| Referencia V9 | 20 m | 10,75° | 15,99° | 6,85 % | 0,42 % | 20,00 |

Estos cambios proceden de reevaluar líneas idénticas. La pendiente máxima local del DEM puede diferir de la inclinación en la dirección de avance y de la registrada por el vehículo.

## 4. Recalcular los caminos por separado

Se ejecutó A* con ocho vecinos y el mismo perfil experimental equilibrado en las tres rejillas. Se fijaron pesos 1, 2 y 5, media entre extremos, k↑ = 6, k↓ = 2,5, p = 1, límite direccional de 12° y penalización Aeb desactivada. Se conservaron las restricciones de esquinas, nodata y clase 4. Usar el coste antiguo de V9 en este barrido añadiría dependencia de la longitud del paso. V9 queda como control fijo y como origen de la rejilla suavizada.

| Rejilla del plan regional | Longitud | Distancia media simétrica a JPL | JPL a ≤100 m | Metros de la ruta en clase 4 al reevaluar a 20 m |
|---|---:|---:|---:|---:|
| 100 m suavizado | 17 305,73 m | 655,95 m | 11,95 % | 323,43 |
| 100 m sin filtro | 19 704,31 m | 773,31 m | 13,56 % | 20,00 |
| 20 m | 20 483,86 m | 948,81 m | 6,00 % | 0,00 |

El cero de la última fila es consecuencia del bloqueo impuesto al planificar sobre el mismo mapa. No valida seguridad. La distancia simétrica promedia los dos sentidos de la comparación punto a segmento, con intervalos de hasta 5 m ponderados por longitud. Los extremos publicados se llevan al centro de sus respectivas celdas. Los desplazamientos regionales son 33,00 y 38,47 m a 100 m y 10,52 y 7,55 m a 20 m. El resultado combina cambios de discretización, relieve, conectividad y ajuste de extremos. El plan entre extremos omite las paradas y decisiones científicas reales.

En Hawksbill Gap, soles 537–542, la separación media cambia de 26,55 m a 11,96 m y 14,30 m respectivamente. Las longitudes son 482,51 m, 482,51 m y 454,56 m frente a 431,34 m proyectados de JPL. La rejilla más fina no siempre aproxima más la trayectoria. El JSON conserva los 12 planes de cuatro casos, incluidos el tramo de los soles 538–539 y la referencia CTX. Cada plan se volvió a evaluar en las tres rejillas.

## Reproducción y control

Extraer el archivo privado `MARS_NAV_C4_datos.zip` en una carpeta `datos` junto al repositorio. Incluye las entradas originales, etiqueta y huellas. Ejecutar desde la raíz de la rama experimental con Python 3.12 en un entorno virtual. Las fuentes dinámicas de JPL pueden haber cambiado, por lo que se verifican los bytes antes de calcular.

```sh
python -m pip install -r requirements-research.txt
python -m scripts.ctx_scale ../datos/CTX/M20_JezeroCrater_CTXDEM_20m.tif ../datos/nasa ../salida
python -m scripts.plot_ctx_scale ../salida ../datos/nasa ../figuras
python -m unittest discover -s tests
```

Comparar `scale.json` y `waypoints.csv` con los archivos de esta carpeta. En el entorno de prueba dos ejecuciones produjeron archivos idénticos. Se reprodujeron las cifras de la evidencia previa del 24 de diciembre y las rutas experimentales de la rejilla V9 del [ensayo anterior](PERSEVERANCE.md). Pasaron 40 pruebas, incluyendo seis nuevas de coincidencia de máscaras, tramos discontinuos, bloqueo, transiciones y regresión de los resultados. Entorno Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, Rasterio 1.5.2, PyProj 3.8.0 y Shapely 2.2.0.

**Registro de asistencia.** ChatGPT (Dot) ayudó a localizar el producto y preparar el primer ensayo archivado. ChatGPT Codex de OpenAI asistió en la nueva descarga, verificación, código, evaluación, pruebas, figuras y bitácora. La máscara común, la ventana 3 × 3 y la selección del perfil para el barrido son decisiones de análisis. Este ensayo se ejecuta fuera de la API. No modifica los datos, el motor, la interfaz ni producción.

**Revisión de autores pendiente.** Anotar revisor, fecha y revisión de Git. Comprobar la alineación de ortoimagen y DEM con rasgos identificables, inspeccionar los soles 1264, 1478 y 1519 y revisar las pendientes extremas. No inferir el ángulo del chasis ni calibrar un umbral operacional con estas observaciones. Bitácora de ingeniería para verificación humana.
