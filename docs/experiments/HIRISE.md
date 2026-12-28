# Jezero · ¿Qué cambia con HiRISE en las 21 discrepancias de CTX?

**Bitácora de investigación del 28 de diciembre de 2026.** Se mantiene la referencia [V9](https://github.com/stefano-tg/MARS-NAV/commit/f22f4e6f045195e9f97f9145433cf7de4ecf2786). El análisis se ejecuta fuera del planificador. Se conservan el filtro original de selección y el corte estricto de 15°. La pendiente de un modelo de elevación y la inclinación del chasis son magnitudes diferentes. El corte sirve para comparar resultados y carece de validación como límite operativo.

[21 casos](hirise_21.csv) · [551 registros](hirise.csv) · [Resultados completos](hirise.json) · [Extracción](../../scripts/hirise_windows.py) · [Análisis](../../scripts/hirise_compare.py) · [Figura](../../scripts/plot_hirise.py) · [Pruebas](../../tests/test_hirise.py)

## Pregunta y resultado

El [contraste previo](ATTITUDE.md) identificó 21 posiciones finales con inclinación del chasis superior a 15° y pendiente CTX de 20 m igual o inferior a 15°. Se congeló esa selección antes de consultar HiRISE. Las 21 tienen datos de relieve HiRISE utilizables y corresponden a 20 píxeles distintos. Los soles 1363 y 1400 comparten celda. Contar posiciones no equivale a contar observaciones independientes.

- En 19 de 21 posiciones, la pendiente de HiRISE a 1 m queda más cerca de la inclinación del chasis que la pendiente de CTX. Las excepciones son los soles 474 y 1519.
- En 16 de las 21, HiRISE también supera los 15°. En cinco casos persiste la discrepancia.
- El error absoluto medio (MAE) de inclinación en estos 21 casos pasa de 6,946° con CTX a 2,439° con HiRISE a 1 m. Con las mismas elevaciones HiRISE promediadas en la malla CTX, el MAE es 4,455° y seis posiciones superan los 15°. La selección favorece observar mejoras respecto de CTX, de ahí la comparación adicional sobre toda la cobertura común.

| Sol | Chasis (°) | CTX 20 m (°) | HiRISE 1 m (°) | Celdas HiRISE >15° de 9 |
|---:|---:|---:|---:|---:|
| 456 | 15,95 | 12,41 | 13,32 | 3 |
| 795 | 18,28 | 1,64 | 13,09 | 0 |
| 1142 | 15,75 | 11,28 | 11,75 | 0 |
| 1519 | 16,84 | 14,56 | 14,45 | 5 |
| 1601 | 15,02 | 10,28 | 12,66 | 0 |

La última columna recorre la celda central y los ocho vecinos inmediatos, sin elegir el mejor ajuste. De los 21 casos, nueve superan 15° en las nueve celdas, tres en ninguna y nueve cambian de lado según la celda. Este control describe sensibilidad espacial. No estima una probabilidad de peligro ni una distribución del error de localización. El sol 1601 está a solo 0,021° del corte en el chasis.

**Dos contraejemplos.** En el sol 175, CTX da 4,34°, HiRISE 20,76° y el chasis 19,83°. En el sol 474, la estimación de HiRISE llega a 28,92° frente a 16,02° del chasis. En este último caso supera el corte pero aumenta el error angular. La coincidencia de una categoría puede esconder un error grande.

## Comparación sin seleccionar por desacuerdo

De 551 posiciones, 33 quedan fuera del rectángulo TRN y otras 36 carecen de una pendiente nativa utilizable. Quedan 482 pendientes HiRISE a 1 m. El sol 1688 carece de soporte completo para la pendiente agregada de 20 m. Se comparan las **mismas 481 posiciones** en las cuatro superficies. En ellas el chasis supera 15° en 51 ocasiones. Cada registro tiene el mismo peso.

| Superficie | MAE (°) | RMSE (°) | Sesgo (°) | r | Ambos >15° | Solo chasis >15° | Solo terreno >15° |
|---|---:|---:|---:|---:|---:|---:|---:|
| CTX 20 m | 2,438 | 3,489 | −0,766 | 0,803 | 30 | 21 | 18 |
| HiRISE TRN 1 m | 1,918 | 2,672 | +0,206 | 0,884 | 40 | 11 | 21 |
| HiRISE TRN promediado a 20 m | 1,727 | 2,565 | −0,621 | 0,895 | 35 | 16 | 15 |
| DEM orbital PLACES 1 m, mixto | 1,796 | 2,526 | +0,227 | 0,896 | 38 | 13 | 20 |

Para el error e = pendiente del terreno − inclinación del chasis, MAE = media de |e|, RMSE = raíz de la media de e² y sesgo = media de e. La correlación r de Pearson es adimensional. Se evaluó el valor sin redondear de cada cálculo, con las entradas del CSV anterior a seis decimales.

Los 11 desacuerdos de HiRISE a 1 m con el chasis por encima de 15° incluyen los cinco anteriores y **seis que CTX sí situaba por encima** en los soles 1156, 1252, 1362, 1451, 1454 y 1470. Por ejemplo, en el sol 1454 se pasa de 16,32° en CTX a 10,18° en HiRISE, con 17,21° en el chasis. La separación de normales baja de 29,67° a 20,20° y sigue siendo grande.

El menor MAE global corresponde al promedio de HiRISE a 20 m. El mayor recuento de coincidencias por encima de 15° corresponde a HiRISE nativo. Cambiar el producto a igual tamaño de celda también cambia los resultados. La resolución por sí sola no explica las diferencias. Conservar ambos indicadores evita confundir acuerdo angular con seguridad de paso.

### Sensibilidad y calidad

- Al dar el mismo peso total a cada una de las 355 celdas CTX comunes, el MAE de inclinación es 2,325° para CTX, 1,923° para HiRISE nativo y 1,622° para HiRISE agregado. Al omitir por turno cada uno de los 79 sitios, la diferencia de MAE entre HiRISE nativo y CTX permanece entre −0,566° y −0,442°. Es un control descriptivo.
- Los [metadatos del USGS](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/HiRISE/JEZ_hirise_soc_006_DTM_MOLAtopography_DeltaGeoid_1m_Eqc_latTs0_lon0_blend40.xml) advierten de problemas de paralaje en el par occidental Jezero_CR. Se marcaron conservadoramente las envolventes de [CR norte](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/HiRISE/DTM_MOLAtopography_DeltaGeoid_Jezero_CR_NORTH_Edited_affine_1m_Eqc_latTs0_lon0.xml) y [CR sur](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/HiRISE/DTM_MOLAtopography_DeltaGeoid_Jezero_CR_SOUTH_Edited_affine_1m_Eqc_latTs0_lon0.xml). Incluyen 14 de las 21 posiciones. Estar en un rectángulo no identifica qué par contribuyó al píxel final del mosaico. Fuera de ambos quedan 255 posiciones comunes con MAE de 2,431° en CTX, 1,840° en HiRISE y 1,719° en HiRISE agregado.
- La cuadrícula de 1 m representa el muestreo del producto. La calidad del estéreo, la localización, el apoyo de las ruedas, la suspensión y la geometría subpíxel pueden influir. Este diseño no identifica la contribución causal de cada factor. Son posiciones finales de la misión. No se observaron los máximos entre ellas ni se etiquetaron incidentes.

## Fuentes y método

1. Se usaron [posiciones localizadas MMGIS](waypoints.csv) y [orientaciones PLACES](attitude.csv) vinculadas por sol y Site/Drive. Se verificaron sus SHA-256. Para cabeceo y balanceo se reusó el rumbo publicado y el modelo de plano tangente del estudio previo. La pendiente total depende del relieve y es independiente del rumbo.
2. El producto principal es el mosaico [USGS HiRISE TRN de Fergason y colaboradores, 2020](https://doi.org/10.5066/P9REJ9JN), [GeoTIFF original](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/HiRISE/JEZ_hirise_soc_006_DTM_MOLAtopography_DeltaGeoid_1m_Eqc_latTs0_lon0_blend40.tif). Se verificó el ETag multipart de 220 partes de 8 MiB salvo la última. [PLACES v17.0](https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/data_maps/) aporta un control adicional. El [SIS, sección 5.2](https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/document/Mars2020_Rover_PLACES_PDS_SIS.pdf) explica que su DEM contiene HiRISE con relleno CTX. Se comprobaron el IMG y el XML contra el manifiesto MD5 del PDS. Este control comparte fuentes con los otros productos.
3. En la esfera de radio 3 396 190 m, x = R λ cos φ₀ e y = R φ, con longitud este y latitud planetocéntrica en radianes. El paralelo φ₀ es 0° en TRN y 18,4663° en CTX y PLACES. La columna crece hacia el este y la fila hacia el sur. Se seleccionó la celda que contiene la posición. Se verificaron las coordenadas con PyProj y cada recorte contra el raster original.
4. El paso este físico es Δx cos φ / cos φ₀ y el norte es Δy en valor absoluto. Se calcularon diferencias centradas entre vecinos opuestos y la inclinación atan(√(gE² + gN²)) en grados, con gradientes en m/m. Para CTX se conserva el cálculo previo. El control `ctx_local` aplica el factor local y cambia el MAE en menos de 0,001°. Se exige un centro y cuatro vecinos válidos.
5. Para el control de escala se promediaron **elevaciones** HiRISE sobre las huellas exactas de las celdas CTX con pesos de área de intersección en el plano proyectado. Después se derivó la pendiente. Cualquier ausencia con peso positivo invalida ese promedio. Este control cambia el área de muestreo y la separación de los puntos usados en la derivada. No simula la óptica de CTX.
6. En los CSV, `focus` marca los 21 originales, `cr_box` las envolventes occidentales, `tilt` el chasis, `ctx` el control previo, `trn` HiRISE nativo, `trn20` su agregado y `places` el DEM mixto. `trn_normal` es la separación angular entre las normales al terreno y al chasis. `above_of_9` cuenta celdas del entorno que superan el corte. Las celdas vacías indican falta de soporte.

## Reproducción y asistencia

Desde la raíz de la rama experimental, usar Python 3.12 y finales de línea LF en los CSV del repositorio. El paquete compacto privado contiene los recortes sin interpolar y metadatos. Extraerlo en `../datos_hi`. Para regenerar las ventanas desde las fuentes completas se puede ejecutar `python -m scripts.hirise_windows ../trn.tif ../m20_orbital_dem.img ../datos_hi/windows.npz`. Se verifican las huellas de los archivos originales y de las matrices en etapas separadas.

```sh
python -m pip install -r requirements-research.txt
python -m scripts.hirise_compare ../datos_hi/windows.npz ../salida_hi
python -m scripts.plot_hirise ../salida_hi ../MARS_NAV_HiRISE_21.png
python -m unittest discover -s tests
```

ChatGPT/Codex consultó el USGS y NASA PDS, extrajo datos con rasterio, implementó el contraste con NumPy y SciPy, verificó proyecciones con PyProj, generó la figura con Matplotlib y registró el trabajo en GitHub. Pasaron 61 pruebas. Se reprodujeron los dos CSV, el JSON y el PNG byte por byte desde el ZIP en el mismo entorno. Sin modificación de rutas, umbrales ni despliegue.

**Pendiente de revisión humana** comprobar las discrepancias de los soles 175, 474 y 1454, la procedencia del relieve occidental y la interpretación de la comparación. Registro técnico para revisión de los autores. Cualquier manuscrito requiere redacción, verificación y aprobación de los autores y declaración de asistencia material de IA.
