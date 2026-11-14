
from pathlib import Path
import rasterio
from rasterio.windows import Window

BASE = Path(__file__).resolve().parents[1]
RAW = BASE / "data" / "raw"

FILES = [
    "DTEEC_048842_1985_048908_1985_U01.IMG",
    "ESP_048842_1985_RED_C_01_ORTHO.JP2",
]

datasets = []

try:
    for filename in FILES:
        path = RAW / filename

        if not path.exists():
            print(f"ARCHIVO NO ENCONTRADO: {path}")
            raise SystemExit(1)

        ds = rasterio.open(path)
        datasets.append(ds)

        print("\n" + "=" * 55)
        print("ARCHIVO:", filename)
        print("=" * 55)
        print("Formato:", ds.driver)
        print("Dimensiones:", ds.width, "x", ds.height)
        print("Bandas:", ds.count)
        print("Tipo de dato:", ds.dtypes)
        print("Resolucion (m/pixel):", ds.res)
        print("NoData:", ds.nodata)
        print("Transformacion:", ds.transform)
        print("Limites:", ds.bounds)
        print("CRS:", ds.crs)

        # Leer solamente 100 x 100 pixeles
        # para evitar cargar el archivo completo.
        w = Window(
            ds.width // 2,
            ds.height // 2,
            100,
            100
        )

        sample = ds.read(1, window=w, masked=True)

        valid = sample.compressed()

        if valid.size:
            print("Muestra minima:", float(valid.min()))
            print("Muestra maxima:", float(valid.max()))
            print("Pixeles validos:", valid.size)
        else:
            print("Muestra sin datos validos")

    dem, ortho = datasets

    print("\n" + "=" * 55)
    print("COMPARACION GEOGRAFICA")
    print("=" * 55)

    print("Mismas dimensiones:",
          dem.shape == ortho.shape)

    print("Misma transformacion:",
          dem.transform.almost_equals(ortho.transform))

    print("CRS equivalentes:",
          dem.crs == ortho.crs)

    print("Misma resolucion:",
          all(
              abs(a - b) < 1e-7
              for a, b in zip(dem.res, ortho.res)
          ))

    print("\nINSPECCION FINALIZADA")

finally:
    for ds in datasets:
        ds.close()
