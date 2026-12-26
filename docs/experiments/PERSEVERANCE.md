# Perseverance en Jezero | Contraste geométrico con MARS NAV

**Bitácora técnica · 24 de diciembre de 2026.** La separación media entre líneas disminuye en el recorrido regional con el modelo experimental. En Hawksbill Gap aumenta. Una sola longitud o una sola tolerancia oculta esa diferencia. Ninguna de estas medidas valida la seguridad, el consumo o la autonomía del rover.

## Resultados del perfil equilibrado

En la rejilla CTX de V9, A* conecta los centros de las celdas que contienen el inicio y el final publicados. Las simulaciones omiten las paradas intermedias. La columna de cobertura expresa el porcentaje de longitud de la traza de JPL dentro de cada distancia del plan. La columna inversa parte del plan y busca la traza.

| Soles y modelo | Longitud proyectada | Media simétrica | Cobertura a 50 m | A 100 m | A 200 m | Inversa a 100 m |
|---|---:|---:|---:|---:|---:|---:|
| 13–2072 · V9 | 23 735,83 m | 1 121,10 m | 10,63 % | 15,99 % | 26,55 % | 16,15 % |
| 13–2072 · experimental | 17 305,73 m | 655,95 m | 7,68 % | 11,95 % | 22,01 % | 14,40 % |
| 13–2072 · experimental con Aeb | 17 247,19 m | 642,49 m | 8,01 % | 13,04 % | 22,97 % | 16,10 % |
| 537–542 · V9 | 482,51 m | 11,96 m | 100 % | 100 % | 100 % | 100 % |
| 537–542 · experimental | 482,51 m | 26,55 m | 89,69 % | 100 % | 100 % | 100 % |
| 538–539 · ambos modelos | 141,32 m | 13,13 m | 100 % | 100 % | 100 % | 100 % |

La traza regional publicada mide **45 144,13 m** al sumar sus líneas proyectadas. El máximo muestreado entre ambas curvas baja de 4 830,30 m en V9 a 1 987,26 m en la variante experimental. Reducir grandes desvíos puede bajar la media aunque quede menos traza a menos de 100 m. Una ruta más corta entre extremos omite objetivos de la misión. La [descripción de NASA sobre la campaña del delta](https://science.nasa.gov/blog/campaign-2-the-delta-front/) explica la elección entre Cape Nukshak y Hawksbill Gap según observaciones, oportunidades de medición y muestreo. No conocemos la causa de cada desvío. La [figura 3 del estudio RIMFAX](https://pmc.ncbi.nlm.nih.gov/articles/PMC10816720/#F3) contextualiza el subsuelo en los soles 537–539. El radar no mide la pendiente superficial usada aquí.

### Qué cambia al emplear las líneas originales

| Soles | RMC inicial y final | Celdas (fila, columna) | Desplazamiento al centro, inicio y fin | Líneas JPL | Cuerdas entre puntos finales |
|---|---|---|---|---:|---:|
| 13–2072 | 3_0 → 94_0 | (501,255) → (506,132) | 33,00 y 38,47 m | 45 144,13 m | Sin calcular |
| 537–542 | 26_2142 → 26_4200 | (493,231) → (497,229) | 5,80 y 40,22 m | 431,34 m | 418,33 m |
| 538–539 | 26_2548 → 26_3008 | (494,231) → (495,230) | 25,55 y 59,30 m | 99,42 m | 98,72 m |

En el último tramo, la longitud clasificada como moderada representa el 82,03 % de la línea JPL, el 82,28 % de la cuerda y el 50 % de la diagonal entre centros. Para los soles 537–542 las proporciones son 40,13 % en JPL, 39,18 % en las cuerdas, 35,36 % en V9 y 31,07 % en el plan experimental. La discretización del extremo final del tramo corto supera incluso el corredor de 50 m.

### Pendiente y bloqueos en el recorrido regional

Se cortó cada segmento por los bordes de los píxeles y se ponderó cada clase por los metros que la línea ocupa dentro de ella. Los ángulos corresponden al campo de pendiente del DEM suavizado de V9.

| Línea | Baja | Moderada | Alta | Restringida | P95 | Máxima |
|---|---:|---:|---:|---:|---:|---:|
| JPL | 63,62 % | 17,77 % | 15,74 % | 2,87 % | 14,28° | 17,92° |
| V9 | 91,44 % | 8,56 % | 0 % | 0 % | 7,10° | 9,57° |
| Experimental | 90,91 % | 5,51 % | 3,58 % | 0 % | 7,42° | 14,59° |

La pendiente del píxel considera la dirección de mayor inclinación. El límite experimental de 12° se aplica al gradiente de cada paso. Es posible cruzar una celda de pendiente de 14,59° con un paso menos inclinado. Ninguna cifra mide la inclinación de las ruedas.

**32 de 557 posiciones finales** caen en celdas de clase 4, por encima de 15°. Se escogieron también los puntos finales más próximos al 25 %, 50 % y 75 % del acumulado publicado. Los dos primeros corresponden a los soles 436 y 998. El tercero, sol 1478, RMC 73_0, celda (491,146), está bloqueado. Se registró la inviabilidad del itinerario con las tres paradas sin desplazarlas ni flexibilizar umbrales. Revisar resolución, suavizado y registro cartográfico antes de atribuir la discrepancia a una causa física.

## Datos y método

- [Mapa NASA](https://science.nasa.gov/mission/mars-2020-perseverance/location-map/), [líneas MMGIS](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_traverse.json) y [puntos MMGIS](https://mars.nasa.gov/mmgis-maps/M20/Layers/json/M20_waypoints.json). Se usó el corte rotulado sol 2072. Se exigió una línea por cada par consecutivo de puntos finales con el mismo sol de destino, en orden. Los identificadores RMC combinan sitio y desplazamiento. De 562 elementos se aceptaron 556. Los otros seis quedan identificados en [contrast.json](contrast.json). No se añadieron segmentos para tapar separaciones entre líneas, que suman 15,95 m y alcanzan 8,02 m.
- El incremento del campo acumulado `dist_total_m` es **45 279,654 m**. La suma del atributo `length` de las líneas seleccionadas es 45 143,98 m. En el sol 1897 el incremento es 443,422 m y la línea indica 307,86 m. La diferencia de 135,562 m es cercana a los 135,565 m de la entrada intermedia del sol 1896. Las líneas de ambos soles empiezan en 88_4292. Se conservaron los campos originales sin atribuir el desfase a un error ni sumar dos veces una posible superposición.
- PyProj utiliza el WKT del DEM y trata las coordenadas numéricas como longitud este y latitud planetocéntrica. Proyección equirectangular marciana, radio 3 396 190 m, paralelo 18,4663° y meridiano 0°. Diferencia máxima frente a los campos este y norte de JPL, 0,00074 m. [PLACES de NASA PDS](https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/data_localizations/) aportó 463 coincidencias exactas por sitio y desplazamiento en filas ROVER de best_interp.csv, cuyo último sol es 2009. Diferencia máxima de coordenadas, 0,01082 m. Las fuentes comparten información de localización. Es una comprobación de consistencia interna, sin estimación de precisión absoluta. La geometría comparada procede de MMGIS.
- Se usaron tres casos, tres perfiles y tres variantes, con 27 planes. V9 conserva el coste de referencia. Las otras dos variantes usan el rover científico hipotético con y sin la penalización geológica Aeb de la [bitácora de parámetros](README.md). Cambian a la vez la función de coste y el límite direccional respecto a V9. Este ensayo no aísla el efecto individual de cada modificación. Los casos se solapan y no son réplicas independientes.
- Para dos líneas A y B, se subdivide cada segmento de A en intervalos de hasta 5 m. En el punto medio de cada intervalo se mide la distancia mínima al conjunto de segmentos de B. Si el intervalo mide ℓᵢ y la distancia es dᵢ, la media dirigida es Σ(ℓᵢ dᵢ) / Σℓᵢ. Para un radio r, la cobertura es 100 Σ(ℓᵢ · 1[dᵢ ≤ r]) / Σℓᵢ. Se repite en sentido inverso y se promedian las dos medias. Los corredores de 50, 100 y 200 m representan aproximadamente media, una y dos celdas. Son decisiones del ensayo. La distancia de Hausdorff muestreada toma el mayor máximo de ambos sentidos. El método aproxima las métricas continuas e ignora orden temporal, dirección y paradas.

## Reproducción y demostración

Desde la raíz de la rama experimental, con Python 3.12 en un entorno virtual y Node 24, extraer la carpeta `nasa` del archivo privado `MARS_NAV_NASA_sol2072.zip`. Conservar las entradas fuera del control de versiones. El programa verifica las sumas SHA-256 de los tres archivos y de los rásteres antes de comparar. Sin el archivo privado se puede añadir `--download` al comando de comparación. Si las fuentes cambian, se rechaza la descarga para evitar mezclar cortes.

```sh
python -m pip install -r requirements-research.txt
python -m unittest discover -s tests
python -m scripts.compare_perseverance nasa resultados
python -m scripts.plot_perseverance nasa resultados/contrast.json MARS_NAV_Perseverance.png
node --test frontend/tests/terrainGrid.test.js
python -m uvicorn backend.app.deploy_v9:app --host 127.0.0.1 --port 8000
```

Comparar los archivos generados con [los resultados originales](contrast.json) y [la capa visual](../../frontend/public/maps/perseverance.json). La figura usa las líneas originales. La capa del navegador simplifica por separado cada desplazamiento con tolerancia de 2,5 m y redondea a cuatro decimales de píxel. Solo se muestran las métricas precalculadas cuando coinciden vehículo científico, perfil, opción Aeb y secuencia completa de celdas. Se compara contra el mismo perfil de V9.

En otra terminal, usar los [pasos de Vite](README.md#reproducir). En el itinerario vacío elegir **Misión · soles 13–2072**, pulsar **Calcular 3 alternativas** y activar o desactivar la traza dorada. Cambiar a **Terreno 3D** y volver al mapa. Pulsar **Restablecer** y repetir con **Hawksbill Gap · soles 537–542**. En el relieve la línea se superpone para mantenerla visible. La malla de visualización tiene intervalos medios de unos 560 m y exageración inicial de 5×. Todas las métricas se calculan fuera de esa malla.

Para repetir la prueba de navegador, mantener FastAPI activo. Desde la raíz y tras instalar las dependencias del frontend, usar el paquete de pruebas aislado.

```sh
cd frontend/tests/browser
npm install
npx playwright install chromium
npm test
```

En Linux compatible se puede sustituir la instalación y ejecución de Chromium de Playwright por `USE_SWIFTSHADER=1 npm test` con la dependencia opcional incluida. La última prueba provoca deliberadamente un fallo de creación de WebGL y comprueba que siguen visibles el mapa 2D y las tres alternativas.

## Bitácora de verificación

- ChatGPT Codex de OpenAI asistió con la consulta de fuentes, programación, inspección de resultados, pruebas y figura de datos. Las tolerancias de los corredores, muestreo de 5 m, selección de paradas por cuartiles y simplificación visual son decisiones de este ensayo. Los casos cortos provienen del contexto del proyecto. Se conservaron los parámetros previos sin ajustarlos a la traza.
- Se usaron las versiones del [entorno anterior](README.md#registro-de-verificación-y-asistencia), además de PyProj 3.8.0, Shapely 2.2.0, Chromium 143 con SwiftShader, Vitest 4.0.18 y Playwright 1.57.0. Pasaron 34 pruebas Python, 2 de JavaScript, la prueba integrada de navegador y las 54 rutas del control C1. Dos ejecuciones de los 27 planes produjeron el mismo archivo de resultados. Vite compiló con una advertencia de tamaño de los paquetes.
- La corrección 3D usa los índices reales de muestreo de V9, centros de píxel y los mismos triángulos del relieve para interpolar la altura. Se corrigió el intercambio de pesos de fila y columna. Diferencia vertical máxima entre los 28 779 vértices conservados y el DEM en esos índices, 0,00513 m. Esta comprobación no estima el error entre vértices ni el registro de la ortoimagen.
- Revisión humana pendiente. Registrar nombre, fecha, revisión de Git, control de puntos cartográficos, interpretación del sol 1897 y decisión sobre la escala antes de usar las cifras. El [contraste nativo a 20 m](CTX_SCALE.md) se completó el 26 de diciembre. Queda pendiente la comprobación en el equipo y proyector de la ponencia. Este material sirve como registro técnico para los autores.
