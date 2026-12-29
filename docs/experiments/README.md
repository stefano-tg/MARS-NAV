# MARS NAV · Ensayos de planificación en Jezero

**Bitácora de ingeniería del 24 de diciembre de 2026.** La rama `experimental/espace-2027` conserva la referencia [V9](https://github.com/stefano-tg/MARS-NAV/commit/f22f4e6f045195e9f97f9145433cf7de4ecf2786) como control. La base de la rama es `47d37ec`, que solo modificó el README respecto a esa revisión. No se ha solicitado fusionar ni desplegar. Las magnitudes siguientes corresponden a rutas calculadas en una malla de ocho vecinos y a ensayos sintéticos. Ninguna constituye validación operacional.

## Contraste con datos de la misión

[Seis escalas de HiRISE y avisos espaciales](TERRAIN_SCALES.md) reserva siete franjas geográficas, compara las 481 posiciones comunes y documenta los desacuerdos que quedan sin aviso.

[HiRISE y las 21 discrepancias de CTX](HIRISE.md) compara la inclinación del chasis con 481 posiciones de cobertura común y separa el efecto de promediar el relieve.

[Orientación del chasis y relieve CTX](ATTITUDE.md) compara 551 posiciones con PLACES y estudia los desacuerdos del umbral de 15° y del sol 1454.

[Pendiente longitudinal y transversal](DIRECTION.md) analiza las 48 posiciones restringidas a 20 m y el efecto de añadir un filtro por dirección a los cuatro casos de C4.

[Perseverance, soles 13–2072](PERSEVERANCE.md) recoge el ensayo posterior con líneas NASA/JPL, controles PDS y la verificación 2D y 3D.

## Reproducir

Usar un entorno virtual separado, Python 3.12 y Node 24. Desde la raíz del repositorio, en esta rama, con el entorno activo:

```sh
python -m pip install -r requirements-research.txt
python -m unittest discover -s tests -v
python -m scripts.experiment_c1 resultados_c1
python -m scripts.experiment_espace
python -m scripts.analyze_multiscale_slope
python -m uvicorn backend.app.deploy_v9:app --host 127.0.0.1 --port 8000
```

En una segunda terminal, desde la raíz:

```sh
cd frontend
npm ci
npm run build
npm run dev
```

Abrir [el laboratorio local](http://127.0.0.1:5173/v9.html) en el puerto de Vite. La interfaz usa por defecto la API local en el puerto 8000. Si VITE_API_URL apunta a una API anterior, el laboratorio rechaza el cálculo. Elegir **Caso CTX de referencia**, calcular y alternar exploradores. Para el otro ensayo pulsar **Restablecer**, elegir **Ejemplo Aeb**, usar el rover científico y comparar la ruta conservadora con la penalización desactivada y activada. Los resultados se invalidan al cambiar entradas.

## Definiciones y controles

- El DEM regional CTX tiene 1014 filas y 892 columnas. Los píxeles miden 99,910314 × 99,940828 m. El CRS es equirectangular sobre una esfera de radio 3 396 190 m con paralelo estándar 18,4663° y meridiano central 0°. Las celdas se indican desde cero en orden fila, columna. El metadato de la API incluye WKT y transformación GDAL.
- Los endpoints POST `/v9/routes/compare` y `/v9/routes/mission` conservan el enrutamiento anterior cuando solo se proporcionan puntos. Para activar el experimento se envía `vehicle` con valor `science`, `scout`, `cargo` o `eva`. La respuesta devuelve parámetros, modelo y recursos. El servidor usa la velocidad del vehículo en este modo. La interfaz elimina la recomendación anterior por puntaje sin calibrar.
- C1. Distancia horizontal d en m, gradiente dirigido g = Δz/d en m/m, sin convertir porcentajes a grados por identidad. En V9 el factor de ascenso era 1 + max(0,Δz)/(5 m). En `grade_matched`, k = 20 iguala el paso de 100 m exactos y se mantiene fijo al cambiar de escala. En `grade_guide` se prueban k = 6 y p = 1 para equilibrada, k = 10 y p = 1,2 para conservadora. En la rampa uniforme de 100 m con 10 m de subida, dividir un paso en cinco cambia el factor V9 de 3 a 1,4. El control lo mantiene en 3 y equilibrada con k = 6 lo mantiene en 1,6.
- C2. `grade_down` añade solamente el término de descenso. El factor es 1 + k↑ max(g,0)^p + k↓ max(−g,0)^p. Los valores k↓ son 2,5 y 4. El modelo `scientific` aplica además la media de los pesos de las dos celdas. Los pesos de clase son (1,2,5) y (1,3,8). Los pasos cuestan como mínimo d, por lo que la distancia horizontal al destino sigue siendo una heurística consistente por desigualdad triangular. Corta minimiza distancia, sujeta a las mismas restricciones de paso.
- C3. Se rechazan pasos si |g| supera tan(θ límite). Los escenarios hipotéticos de ciencia, reconocimiento, carga y EVA usan 12°, 10°, 8° y 8°. No confundir con el ensayo sintético de 8 % y 12 %. El coste de búsqueda se expresa en metros ponderados. El presupuesto eléctrico se calcula después, sin optimizar batería. Para rovers, E de tracción en kWh = m · 3,721 · (Crr · d + ascenso) / (η · 3 600 000), con m en kg incluyendo equipo, d horizontal y ascenso acumulado en m, y η = 0,65. Se suman auxiliares durante todo el itinerario e instrumentos durante las paradas intermedias, en kW por horas. Se omiten regeneración, pérdidas de frenado y deslizamiento. En EVA solo se informa electricidad auxiliar e instrumental. Masas, límites, velocidades, potencias y coeficientes son hipótesis del escenario, sin calibración NASA.
- C4. [Resultados de pendiente](slopes.json). Al mantener la malla de 100 m, aplicar el filtro gaussiano normalizado de σ = 1 celda cambia el P95 regional de 16,02° a 14,37° y la proporción >15° de 5,99 % a 4,40 %. Se reproducen las 904 488 etiquetas de V9. Sobre la misma polilínea equilibrada de V9 se recortan los pasos por bordes de celdas, con distancias moderadas de 37,87 % y 34,01 %. Esto aísla el suavizado. El [ensayo de resolución del 26 de diciembre](CTX_SCALE.md) añade el DEM nativo, compara la misma superficie y las mismas líneas, analiza los puntos restringidos y recalcula 12 rutas.
- C5. La capa local SIM 3464 de V9, simplificada en origen, se rasteriza sin reproyectarla como coordenadas terrestres. Las unidades se cuentan por centro de celda. Las celdas tocadas por Aeb incluyen contactos con bordes. La exposición usa media longitud por extremo. Si se solicita la hipótesis Aeb, basta un extremo marcado para multiplicar el coste por 1 + k Aeb, con k = 0,8 o 1,8 según perfil. No se asigna peligrosidad física a la unidad. Una zona sin cartografía carece de información y no recibe penalización específica. Esto puede favorecer zonas desconocidas. La cobertura se informa por separado. No se ha calibrado un índice de valor científico.
- C6. En el modelo experimental cada extremo recibe la mitad del tramo. En (494,231) a (495,230), la exposición moderada original de 0 % y 100 % en sentidos opuestos se convierte en 50 % en ambos. Es una prueba de rejilla. Los ángulos de trayectoria usan |atan(g)|, con P95 ponderado por distancia y máximo sobre todos los pasos. Los nodos expandidos excluyen el destino. El tiempo corresponde a la suma de llamadas del motor en ms y puede variar. Se omite en las tablas archivadas.
- C7. Perfil de elevación con ejes, marcas y unidades. Para medir la alineación relativa del PNG mostrado frente al sombreado CTX, usar `python -m scripts.check_ctx_alignment control_ctx.json` en un entorno gráfico. Seleccionar de 10 a 15 rasgos reconocibles y distribuidos en ambos paneles. Guardar el archivo de pares y documentar la selección. Las coordenadas del PNG se expresan en la extensión visual del DEM por hipótesis. Los residuos tras quitar la mediana se calculan sobre los mismos puntos. El ensayo sintético del cálculo no proporciona un error real. Quedan pendientes los puntos humanos, la verificación de límites y las figuras de presentación.

## Lectura de resultados

[Resultados de las variantes y de las plataformas](routes.json). Para (371,563) → (340,594), sin límite de vehículo, la equilibrada pasa de 4732,01 m en `grade_guide` a 4849,08 m al añadir descenso. Con el modelo completo y el rover científico mide 4790,54 m frente a 5048,90 m con el logístico. Con 2,6 kg de equipo, sin paradas y bajo estos supuestos, sus consumos modelados son 0,936 y 1,786 kWh. No se pueden comparar como mediciones de plataformas reales.

La referencia carece de cobertura SIM 3464 en los centros recorridos. El ejemplo adicional (483,210) → (483,220) se escogió tras buscar deliberadamente un caso sensible a Aeb. Con el rover científico y el perfil conservador, la distancia pasa de 999,10 a 1081,91 m al activar la hipótesis y la fracción de recorrido en celdas tocadas por Aeb pasa de 40 % a 0 %. Ilustra el comportamiento del algoritmo. No es una muestra representativa.

## Registro de verificación y asistencia

- ChatGPT Codex de OpenAI ayudó en auditoría, código, pruebas y análisis. Parámetros conceptuales tomados de la guía técnica del proyecto, secciones de costes y vehículos, y de los supuestos previos de V9. El control k = 20 y el caso ilustrativo Aeb son decisiones del experimento. Los identificadores SHA-256 de los rásteres constan en los JSON.
- Python 3.12.16, NumPy 2.3.5, Rasterio 1.5.2, SciPy 1.17.0, FastAPI 0.141.1, Node 24.24.0. Se ejecutaron 29 pruebas, el control C1 de 54 ejecuciones y la compilación Vite. Se ensayó React con DOM simulado y API HTTP local, cambiando de explorador, activando Aeb y comprobando dos exportaciones JSON. La verificación de WebGL se realizó en el [ensayo posterior](PERSEVERANCE.md).
- Verificación de autores pendiente. Anotar fecha, revisor, versión, observaciones y decisiones de sensibilidad, contraste cartográfico y validación externa antes de usar las cifras. Este registro técnico no es texto para insertar en el manuscrito.
