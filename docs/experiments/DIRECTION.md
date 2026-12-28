# Jezero · Pendiente longitudinal y transversal sobre CTX de 20 m

**Bitácora de ingeniería del 28 de diciembre de 2026.** Se examinó si la dirección local de movimiento explica la presencia de Perseverance en las 48 posiciones finales que superan 15° en el [ensayo C4](CTX_SCALE.md). Se evaluó después un filtro adicional sobre las rutas A* de 20 m. El uso de dos componentes cambia la interpretación de los puntos. Los datos no justifican eliminar el bloqueo original ni elegir un límite de seguridad para un rover.

[Detalle de los 48 puntos](direction_points.csv) · [Métricas por trayectoria](direction.json) · [Planes con y sin filtro](direction_replan.json) · [Pruebas](../../tests/test_ctx_direction.py)

## 1. Geometría y límites

Se conservaron las [líneas NASA/JPL](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_traverse.json) y los [puntos finales MMGIS](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_waypoints.json) del corte sol 2072 y el [DEM CTX de USGS](https://astrogeology.usgs.gov/search/map/mars_2020_science_investigation_ctx_dem_mosaic). Las sumas SHA-256 se validan contra los insumos de C4. El gradiente local g = (∂z/∂E, ∂z/∂N) usa diferencias finitas en metros sobre el DEM nativo sin suavizar. Las filas crecen hacia el sur y el espaciado firmado de ese eje es −20 m. Con u = (uE,uN) unitario en el sentido de la marcha y v = (−uN,uE) hacia la izquierda se calculan, en grados,

- θmáx = atan(‖g‖), inclinación máxima del terreno en la celda.
- θL = atan(g · u), positiva cuesta arriba.
- θT = atan(g · v), positiva cuando el terreno asciende a la izquierda.

El código verifica tan² θmáx = tan² θL + tan² θT. Al invertir la marcha cambian los signos de ambas componentes. Los umbrales se aplican a los valores absolutos. La proyección del gradiente sobre el plano horizontal no mide cabeceo ni balanceo del chasis. El campo original de JPL `tilt` se conserva como metadato sin intervenir en la clasificación. La orientación del vehículo detenido puede diferir del rumbo geométrico de llegada.

El control A* de C4 bloquea celdas con θmáx > 15° y pasos con |atan(Δz/d)| > 12°, donde d es la distancia horizontal entre centros y Δz la diferencia de alturas. Esa secante puede diferir de θL estimada en cada extremo. Los límites transversales de 8°, 12° y 15° son hipótesis exploratorias. Los dos componentes con límite de 12° forman un criterio distinto del umbral de 15° sobre la magnitud. Cuando θL y θT son 12° a la vez, θmáx alcanza aproximadamente 16,73°. Una componente de 13° y la otra nula producen el efecto inverso.

## 2. Dirección de llegada en posiciones restringidas

Se confirmó la pertenencia de los 48 RMC a las 31 celdas nativas distintas del ensayo original. Para cada punto se usa la cuerda que une el inicio de los últimos W metros de arco de su desplazamiento con el final de la línea. Se interpola sobre la polilínea proyectada, sin cruzar al desplazamiento anterior ni mover el punto. Si el desplazamiento mide menos de W, se utiliza la longitud disponible. No se asigna rumbo a una cuerda nula. Las diferencias entre los extremos de línea y las posiciones de muestreo se verifican con tolerancia de 0,05 m. Es un control de correspondencia entre ficheros, sin inferencia de exactitud absoluta.

| Ventana de llegada | Solo L >12° | Solo T >12° | Ambas >12° | Ambas ≤12° | Sin rumbo |
|---|---:|---:|---:|---:|---:|
| Hasta 5 m | 31 | 14 | 1 | 1 | 1 |
| Hasta 20 m | 28 | 15 | 3 | 1 | 1 |
| Hasta 40 m | 27 | 15 | 4 | 1 | 1 |
| 20 m completos, subconjunto de 27 | 19 | 7 | 1 | 0 | 0 |

Con W = 20 m, 16 puntos cumplen el límite longitudinal. En 15 de ellos la componente lateral supera 12°. La única posición dentro de ambos límites es la del sol 1150. Con W = 5 m pasa a ser la del sol 1549. Ocho posiciones cambian de categoría entre las tres ventanas y dos cambian de lado del criterio conjunto. Los soles 1154 y 1195 tienen desplazamientos inferiores a 0,5 m. El sol 1279 tiene longitud nula. No son 48 observaciones independientes.

Con el mismo máximo longitudinal de 12° y W = 20 m, el número de puntos dentro de ambos límites es 0, 1 y 9 de 47 para límites laterales de 8°, 12° y 15°. En los 27 desplazamientos con ventana completa los recuentos son 0, 0 y 2. Estas cifras describen un escenario hipotético sin el veto de 15° exclusivamente para estudiar las componentes. Las 48 posiciones siguen bloqueadas al aplicar la regla original.

**Sol 1478, RMC 73_0.** Los últimos 9,15 m disponibles forman una cuerda de 4,95 m. θmáx = 16,22°, θL = +10,24° y θT = −12,84°. Con solo los últimos 5 m, θL = −4,17° y θT = −15,72°. La categoría lateral se conserva, aunque se invierte el signo longitudinal. El giro y el tramo corto limitan cualquier interpretación física. En el CSV, azimut se mide desde el norte en sentido horario. Los sufijos indican la ventana solicitada y `arc_m` la longitud usada. L, T y LT indican las componentes que exceden el umbral, `within` indica que ninguna lo excede y `undefined` ausencia de rumbo.

## 3. Trayectoria de Perseverance y controles

Se cortó cada segmento de las 556 líneas en los bordes de los píxeles. Se ponderó por longitud, sin interpolar huecos. Se compararon dos estimaciones de dirección, el segmento original y una cuerda ±10 m alrededor del punto medio de cada fracción, limitada por los extremos de cada línea. El P95 usa los valores absolutos y pesos en metros.

| Magnitud sobre 45 144,13 m de traza | Segmento original | Cuerda centrada |
|---|---:|---:|
| P95 de θmáx | 15,31° | 15,31° |
| P95 de la componente longitudinal | 12,67° | 12,59° |
| P95 de la componente transversal | 12,23° | 12,22° |
| Longitud con θmáx >15° | 2 655,61 m | 2 655,61 m |
| De esa longitud, ambas componentes ≤12° | 87,75 m | 108,79 m |
| Con θmáx ≤15° y al menos una componente >12° | 2 705,99 m | 2 632,90 m |

La prueba por distancia incluye el recorrido entre posiciones finales. No corresponde a una proporción de puntos. El máximo transversal pasa de 28,55° a 19,29° según el estimador de dirección. Esta variación desaconseja usar un máximo aislado como calibración. El archivo conserva las métricas de la traza regional, Hawksbill Gap y los soles 538–539, los planes históricos V9 equivalentes y las 12 rutas calculadas en C4, todas reevaluadas en CTX de 20 m.

## 4. Efecto sobre el planificador

En la [rama experimental](../../backend/app/routing/engine.py), `step_filter` es opcional y solo admite el modelo científico. El [ensayo aislado](../../scripts/ctx_direction_replan.py) exige que ambos extremos de cada paso cumplan los límites de las dos proyecciones. El filtro solo descarta aristas adicionales. Conserva el bloqueo de 15°, el control entre centros de 12°, las esquinas, la máscara, los pesos, la heurística y las coordenadas de C4. Eliminar aristas sin cambiar los costes de las restantes mantiene la consistencia de la heurística original. No se ha activado el filtro en la API ni en la web.

| Plan regional a 20 m | Distancia | Máx. secante | Máx. longitudinal | Máx. transversal | Separación media simétrica de JPL | Traza a ≤100 m del plan |
|---|---:|---:|---:|---:|---:|---:|
| Control C4 | 20 483,86 m | 11,81° | 12,39° | 11,73° | 948,81 m | 6,00 % |
| L ≤12° y T ≤12° | 20 519,01 m | 10,75° | 11,73° | 11,73° | 950,74 m | 6,00 % |
| L ≤12° y T ≤8° | 24 182,38 m | 9,98° | 9,80° | 7,93° | 3 606,49 m | 3,86 % |

El primer cambio (+35,15 m) se origina en el **control longitudinal local**. En el plan inicial, 14,14 m superan 12° longitudinales y ningún tramo supera 12° laterales. La secante inicial sí respeta el límite. El segundo cambio, con el mismo límite longitudinal y un lateral de 8°, lleva al corredor sur. La referencia CTX (4 998,97 m), Hawksbill Gap (454,56 m) y el tramo de los soles 538–539 (116,57 m) mantienen la misma secuencia de celdas en los tres ensayos. Las rutas solo conectan los extremos, sin reproducir las paradas de la misión. Ni la coincidencia ni el coste determinan seguridad.

## 5. Reproducción, asistencia y revisión pendiente

Extraer el archivo privado de C4 `MARS_NAV_C4_datos.zip` en una carpeta `datos` junto al repositorio. Desde la raíz de la rama experimental, en el entorno de Python 3.12 del [ensayo C4](CTX_SCALE.md), ejecutar lo siguiente.

```sh
python -m pip install -r requirements-research.txt
python -m scripts.ctx_direction ../datos/CTX/M20_JezeroCrater_CTXDEM_20m.tif ../datos/nasa ../salida
python -m scripts.ctx_direction_replan ../datos/CTX/M20_JezeroCrater_CTXDEM_20m.tif ../datos/nasa ../salida
python -m scripts.plot_ctx_direction ../salida/direction_points.csv ../pendientes.png
python -m scripts.plot_direction_routes ../datos/CTX/M20_JezeroCrater_CTXDEM_20m.tif ../salida/direction_replan.json ../rutas.png
python -m unittest discover -s tests
```

- Base de Git 762b7c0. Se verificaron los archivos de C4 contra la rama, los hashes de entrada, la orientación de los ejes, la inversión del recorrido y la conservación de longitudes. Las dos ejecuciones del diagnóstico produjeron archivos idénticos. Las dos ejecuciones de A* dieron las mismas métricas y huellas de trayectoria. El último archivo añade las secuencias de los ocho planes con filtro. Los cuatro controles están en [scale.json](scale.json). Pasaron 48 pruebas Python y las 54 rutas de regresión de C1.
- ChatGPT Codex de OpenAI asistió con la programación, las pruebas, los cálculos, las figuras y esta bitácora. Ventanas, controles de consistencia y escenarios angulares son decisiones de análisis. Las fuentes primarias y el modelo de terreno se mantuvieron fijos. Los autores deben comprobar la correspondencia cartográfica, los giros de los soles 1150, 1478 y 1549, las coordenadas de los planes y los supuestos de vehículo antes de interpretar los resultados. Registrar fecha, revisor y revisión de Git. No hay validación operacional.
