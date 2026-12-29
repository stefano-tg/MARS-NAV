# Jezero · Elección de escala y avisos por sensibilidad espacial

**Bitácora del 28 de diciembre de 2026.** En las 481 posiciones de cobertura común, el relieve HiRISE promediado a 5 m obtuvo el menor error absoluto medio de inclinación entre las seis escalas. Conservar CTX de 20 m como referencia regional, estudiar 5 m para estimar el relieve local y mostrar cuándo las escalas discrepan sobre el corte de 15°. Estos resultados se limitan a posiciones finales de Perseverance. El experimento no modifica A*, V9, las clases de riesgo ni el despliegue.

[Protocolo](SCALE_PROTOCOL.md) · [551 posiciones](terrain_scales.csv) · [Resultados completos](terrain_scales.json) · [Cálculo](../../scripts/terrain_scales.py) · [Pruebas](../../tests/test_terrain_scales.py) · [Figura y visor](../../scripts/plot_terrain_scales.py)

## Preguntas y cobertura

Se separaron dos objetivos. El primero es aproximar el ángulo de inclinación total del chasis. El segundo es comprobar si la pendiente y el chasis superan simultáneamente 15°. El umbral es experimental y procede del proyecto. No hay etiquetas de accidente ni de paso seguro.

Se usaron los datos y verificaciones del [ensayo de HiRISE](HIRISE.md) y las [orientaciones PDS PLACES](ATTITUDE.md). De 551 registros emparejados, 482 tienen pendiente HiRISE nativa y 481 admiten las seis escalas. Las 70 exclusiones quedan identificadas con `common=0` y sin predicción de la selección geográfica. Las 481 posiciones ocupan 355 celdas CTX y 79 sitios. Los productos y supuestos son los mismos que en la revisión 70af55c.

El [protocolo previo al cálculo de escalas intermedias](https://github.com/stefano-tg/MARS-NAV/commit/3b7d3173c984eb349a89a466bc043ddb98306d83) fija las franjas, las exclusiones, las métricas y los avisos. CTX y los extremos de 1 y 20 m ya se habían estudiado. La separación geográfica permite evaluar la selección sin consultar las orientaciones de la franja reservada durante su ajuste. Sigue siendo una evaluación retrospectiva en una misma misión. No equivale a validación externa.

## Cálculo en unidades físicas

Se conserva la rejilla original TRN a 1 m nominal. Para 2, 3, 5, 10 y 20 m se promediaron las **elevaciones originales** en cada huella según el área de intersección, con origen CTX en (4 329 000, 1 143 420) m. Las escalas se generan directamente desde TRN. Un hueco de área positiva invalida la celda. Se verificó que las pendientes de 1 y 20 m reproducen la tabla anterior dentro de 0,000001°.

En la proyección equirectangular CTX, el paso físico este es ΔE = s cos φ / cos(18,4663°), donde s es el paso proyectado en metros y φ la latitud planetocéntrica. Para TRN nativo se usa ΔE = 1 m × cos φ. El paso norte ΔN es s. Se calculan los gradientes este y norte con diferencias centradas en m/m, gE = (zE − zO)/(2 ΔE) y gN = (zN − zS)/(2 ΔN). La inclinación del plano es atan(√(gE² + gN²)), convertida a grados. El paso de 5 m separa unos 10 m los centros de las dos celdas usadas por cada derivada. No representa la distancia entre las ruedas. El rumbo publicado solo entra en cabeceo y balanceo.

Para el error e = pendiente estimada − inclinación del chasis se calculan MAE = media de |e|, RMSE = raíz de la media de e² y sesgo = media de e. Pearson r es adimensional. Se usa el ángulo antes del redondeo de presentación. El CSV de entrada conserva seis decimales.

| Producto | MAE (°) | RMSE (°) | Sesgo (°) | r | Ambos >15° | Solo chasis >15° | Solo terreno >15° |
|---|---:|---:|---:|---:|---:|---:|---:|
| CTX 20 m | 2,438 | 3,489 | −0,766 | 0,803 | 30 | 21 | 18 |
| TRN 1 m | 1,918 | 2,672 | +0,206 | 0,884 | 40 | 11 | 21 |
| TRN 2 m | 1,758 | 2,433 | +0,075 | 0,903 | 38 | 13 | 16 |
| TRN 3 m | 1,519 | 2,142 | −0,040 | 0,923 | 37 | 14 | 12 |
| TRN 5 m | 1,417 | 2,068 | −0,243 | 0,930 | 37 | 14 | 13 |
| TRN 10 m | 1,539 | 2,286 | −0,481 | 0,916 | 35 | 16 | 12 |
| TRN 20 m | 1,727 | 2,565 | −0,621 | 0,895 | 35 | 16 | 15 |

El MAE a 5 m fue 41,86 % menor que con CTX de 20 m y 17,94 % menor que con TRN de 20 m. La primera comparación cambia simultáneamente producto y escala. La segunda conserva el producto de origen. Dar el mismo peso a cada celda CTX mantiene el mínimo a 5 m, con 1,360°. En las componentes direccionales, condicionadas al rumbo observado, los MAE a 5 m fueron 1,429° de cabeceo y 1,371° de balanceo.

## Evaluación por zonas

Se reservó una franja de 2 km de ancho por turno. El ajuste excluye también los sitios presentes en la reserva y las posiciones en los 250 m contiguos. La separación mínima observada en coordenada este entre ajuste y prueba fue 264,91 m. Cada posición aporta una sola predicción de prueba. La última columna se calcula después de elegir la escala, y sirve para mostrar heterogeneidad local.

| Franja oeste a este | Inicio E (km) | Ajuste | Excluidos | Prueba | Chasis >15° | Elegida por MAE | Menor MAE en prueba |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 4342 | 402 | 25 | 54 | 16 | 5 m | 10 m |
| F2 | 4344 | 378 | 33 | 70 | 24 | 5 m | 5 m |
| F3 | 4346 | 375 | 26 | 80 | 4 | 5 m | 3 m |
| F4 | 4348 | 412 | 4 | 65 | 2 | 5 m | 5 m |
| F5 | 4350 | 370 | 49 | 62 | 2 | 5 m | 5 m |
| F6 | 4352 | 372 | 55 | 54 | 2 | 5 m | 5 m |
| F7 | 4354 | 374 | 11 | 96 | 1 | 5 m | 5 m |

Los siete ajustes eligieron 5 m. Al desplazar los límites de las franjas 1 km se repitió la elección en los siete ajustes. En cambio, desplazar media celda la rejilla de 5 m cambia el MAE de 1,417° a 1,428° y cambia de lado del umbral a 14 posiciones. Se conserva el origen inicial.

**El objetivo cambia la decisión.** La segunda selección minimiza ½ × (solo chasis / total de chasis >15° + solo terreno / total de chasis ≤15°). En las franjas F1 y F2 escogió 2 y 5 m, y en las cinco restantes 1 m. Al reunir las predicciones de prueba hubo 16 casos de solo chasis y 17 de solo terreno, con discrepancia equilibrada del 17,66 %. Con franjas desplazadas fue del 14,72 %. De las 51 posiciones con chasis por encima del corte, 40 están en las dos franjas occidentales. El contraste de umbral es sensible a la partición. No se recomienda escoger una escala universal de seguridad. Los controles de calidad del par occidental Jezero_CR en [el ensayo anterior](HIRISE.md) siguen vigentes.

## ¿Qué aporta un aviso?

Un aviso por escala aparece cuando al menos una de las seis pendientes supera 15° y otra no. Un aviso de vecindad hace lo mismo entre el píxel TRN nativo y sus ocho vecinos. Los avisos se calculan únicamente con el relieve. El desacuerdo se mide después, comparando el corte aplicado al modelo y al chasis.

| Aviso | Registros marcados | Desacuerdos a 5 m señalados de 27 | Desacuerdos CTX señalados de 39 |
|---|---:|---:|---:|
| Seis escalas | 58 | 22 | 25 |
| Nueve celdas | 60 | 15 | 16 |
| Cualquiera | 79 | 22 | 28 |

El aviso de escala señala 58 de 481 posiciones (12,1 %). De ellas, 22 discrepan respecto al corte a 5 m. Entre las 423 sin aviso hay cinco discrepancias. En los soles 795, 1142 y 1601 solo el chasis supera 15°. En 1157 y 1246 solo el relieve lo supera. Añadir la vecindad marca 21 posiciones adicionales sin recuperar más discrepancias a 5 m en esta muestra. El aviso incluye la propia escala de 5 m y comparte sus datos. Es un indicador de sensibilidad, sin independencia estadística respecto del modelo.

**Control exploratorio posterior.** En el sol 763 el chasis registra 14,288° y el relieve a 5 m da 0,844°. Ninguna escala supera el corte, aunque el error de 13,444° es el mayor. De 13 errores absolutos superiores a 5°, ocho ocurren sin aviso de escala. Ese recuento se añadió tras revisar el caso y no se usó para seleccionar escalas. Un aviso de cruce de umbral no estima el tamaño del error ni certifica seguridad.

## Reproducción

Con Python 3.12 y archivos de Git en LF, extraer el paquete privado anterior MARS_NAV_HiRISE_datos.zip en ../datos_hi. Los recortes son los mismos del contraste inicial. Para reextraerlos desde los dos originales consultar [las instrucciones de HiRISE](HIRISE.md). Desde la raíz del repositorio ejecutar lo siguiente.

```sh
python -m pip install -r requirements-research.txt
python -m scripts.terrain_scales ../datos_hi/windows.npz ../salida_escalas
python -m scripts.plot_terrain_scales ../salida_escalas ../salida_escalas
python -m unittest discover -s tests
```

El segundo programa inserta la figura y los datos en [la plantilla del visor](../../scripts/terrain_viewer.html). Abrir el HTML generado. En la tabla por sol, `h1` a `h20` son pendientes en grados. `scale`, `neighbor` y `either` usan 1 para aviso, 0 para coincidencia y −1 para datos incompletos. `mae_m` y `balanced_m` contienen el paso elegido en el ajuste externo a la franja. Las columnas terminadas en `_deg` contienen el ángulo de prueba. Los vacíos indican ausencia de predicción o de datos.

**Bitácora de asistencia.** ChatGPT/Codex preparó el protocolo, código, pruebas, figura, visor y registro técnico. Se usaron Python, NumPy, rasterio, SciPy, Matplotlib, Ruff, Playwright con Chromium y GitHub. Pasaron 67 pruebas. Una comprobación sintética inicial asumía una rampa continua al reagrupar píxeles. Se corrigió la expectativa con la integral analítica de las alturas constantes por píxel y se comprobó el límite del error de discretización. El algoritmo de agregación se mantuvo. El CSV, JSON, PNG y HTML se reprodujeron byte a byte en el mismo entorno desde el ZIP. Se probaron las siete opciones de filtro, los cuatro soles destacados y la navegación sin conexión a 1280 y 375 píxeles de ancho.

**Revisión humana pendiente.** Los autores deben contrastar los soles 474, 763, 795 y 1454, el control occidental y el alcance de los avisos antes de la comunicación científica. Esta bitácora documenta el trabajo experimental. El manuscrito queda a cargo de los autores y requiere su propia redacción, verificación, aprobación y declaración de asistencia.
