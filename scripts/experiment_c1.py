"""Run from repository root with python -m scripts.experiment_c1 OUTPUT_DIR."""
import argparse
import csv
import hashlib
import json
from math import hypot
import platform
from pathlib import Path

import numpy as np

from backend.app.routing.engine import ASCENT_PARAMS, PROFILES, compare_profiles

BASE = "f22f4e6f045195e9f97f9145433cf7de4ecf2786"
DATA = Path(__file__).resolve().parents[1] / "data/processed/jezero_regional"
HASHES = {
    "dem": "2bd74335c3ef552d57da317e9a7ae86ba1636485fea4649ea187dbaaaddccad0",
    "risk": "66f919fcb084063b2496f205065c17a37763da63b99b16b1020b8ba63d5a3568",
}
CASES = {
    "reference": ((371, 563), (340, 594)),
    "grid_538_539": ((494, 231), (495, 230)),
    "grid_537_542": ((493, 231), (497, 229)),
}
EXPECTED = {
    "corta": [4380.80, 7.49, 197.84, 38.71, 51.61, 9.68],
    "equilibrada": [4732.01, 18.34, 208.69, 66.42, 33.58, 0.0],
    "conservadora": [4907.61, 19.94, 210.29, 71.0, 29.0, 0.0],
}


def read_grid(kind):
    path = DATA / f"jezero_ctx_{kind}_route_100m.tif"
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[kind]:
        raise ValueError(f"Unexpected V9 file: {path}")
    try:
        import rasterio
    except ModuleNotFoundError:
        from osgeo import gdal
        gdal.UseExceptions()
        ds = gdal.Open(str(path))
        t, crs = ds.GetGeoTransform(), ds.GetProjection()
        image, nodata = ds.ReadAsArray(), ds.GetRasterBand(1).GetNoDataValue()
        reader = "GDAL " + gdal.VersionInfo("RELEASE_NAME")
    else:
        with rasterio.open(path) as ds:
            t, crs = ds.transform.to_gdal(), ds.crs.to_wkt()
            image, nodata = ds.read(1), ds.nodata
            reader = f"Rasterio {rasterio.__version__} / GDAL {rasterio.__gdal_version__}"
    if kind == "dem":
        image[image == nodata] = np.nan
    return image, (t, crs, image.shape), reader


def run(output):
    dem, grid, reader = read_grid("dem")
    risk, grid_r, _ = read_grid("risk")
    t, crs, shape = grid
    if grid != grid_r or shape != (1014, 892) or t[2] or t[4] or not crs:
        raise ValueError("Incompatible grid")
    meta = dict(source=BASE, sha256=HASHES, transform_gdal=t, crs_wkt=crs, shape=shape,
                python=platform.python_version(), numpy=np.__version__, reader=reader,
                ascent_k_p=ASCENT_PARAMS, destination_weights=PROFILES,
                exposure="V9 destination cell, percent of horizontal length")
    rows, paths, samples = [], {}, []
    for name, (a, b) in CASES.items():
        for direction, start, goal in [("AB", a, b), ("BA", b, a)]:
            for model in ("v9", "grade_matched", "grade_guide"):
                results = compare_profiles(risk, dem, start, goal, xres_m=t[1],
                                           yres_m=-t[5], cost_model=model)
                key = f"{name}/{direction}/{model}"
                paths[key] = results
                for p, result in results.items():
                    if name == "reference" and direction == "AB":
                        dist = 0.
                        r0, c0 = start
                        for r, c in result["path"]:
                            dist += hypot((c-c0)*t[1], (r-r0)*t[5])
                            samples.append([model, p, r, c, dist, float(dem[r, c]), int(risk[r, c])])
                            r0, c0 = r, c
                    s = result["stats"]
                    metrics = [s["distance_m"], s["ascent_m"], s["descent_m"],
                               *[s["risk_percent"][i] for i in (1, 2, 3)]]
                    if key == "reference/AB/v9":
                        np.testing.assert_allclose(metrics, EXPECTED[p], rtol=0, atol=0.005)
                    np.testing.assert_allclose(sum(metrics[3:]), 100., rtol=0, atol=1e-9)
                    np.testing.assert_allclose(metrics[1]-metrics[2],
                                               float(dem[goal])-float(dem[start]), atol=1e-9, rtol=0)
                    ref = paths[f"{name}/{direction}/v9"][p]
                    same = result["path"] == ref["path"]
                    if p == "corta" and result != ref:
                        raise AssertionError("Shortest profile changed")
                    rows.append([name, direction, model, p, *metrics, s["total_cost"], same])
    output.mkdir(parents=True, exist_ok=True)
    with (output/"profiles.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["model", "profile", "row", "col", "distance_m", "elevation_m", "class"])
        writer.writerows(samples)
    with (output/"routes.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["case", "direction", "model", "profile", "distance_m", "up_m",
                         "down_m", "low_pct_v9", "moderate_pct_v9", "high_pct_v9",
                         "cost_weighted_m", "same_path_as_v9"])
        writer.writerows(rows)
    for filename, data in [("metadata", meta), ("routes", paths)]:
        (output/f"{filename}.json").write_text(json.dumps(data, ensure_ascii=False,
                                              allow_nan=False, indent=2)+"\n", encoding="utf-8")
    print(f"OK: {len(rows)} routes, including reference metrics and shortest controls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
