"""Synthetic controls and optional CTX integration checks."""

import math
import unittest
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from backend.app.deploy_v9 import app
from backend.app.routing.engine import calculate_route
from backend.app.routing.science import diagnostics, geology, resources
from backend.app.v9_api import DEM, MAPS, RISK


class ModelTests(unittest.TestCase):
    def test_descent_ablation(self):
        risk = np.ones((1, 2), dtype=int)
        z = np.array([[0.0, 10.0]])
        for model, expected in [
            ("grade_guide", 100),
            ("grade_down", 125),
            ("scientific", 125),
        ]:
            for a, b, cost in [(0, 1, 160), (1, 0, expected)]:
                r = calculate_route(risk, z, (0, a), (0, b), 100, 100, cost_model=model)
                self.assertAlmostEqual(r.total_cost, cost)
                self.assertGreaterEqual(r.total_cost, r.distance_m)
                self.assertEqual(r.expanded_nodes, 1)
                self.assertGreaterEqual(r.runtime_ms, 0)

    def test_reverse_symmetry(self):
        risk = np.array([[1, 2, 3]])
        z = np.array([[0.0, 1.0, -4.0]])
        f, b = [
            calculate_route(risk, z, (0, a), (0, c), 10, 20, cost_model="scientific")
            for a, c in [(0, 2), (2, 0)]
        ]
        self.assertEqual(f.path, b.path[::-1])
        self.assertEqual(f.risk_percent, {1: 25.0, 2: 50.0, 3: 25.0})
        self.assertEqual(f.distance_by_risk_m, b.distance_by_risk_m)
        self.assertEqual((f.ascent_m, f.descent_m), (b.descent_m, b.ascent_m))
        self.assertNotEqual(f.total_cost, b.total_cost)

    def test_grade_ratio_not_degrees(self):
        risk = np.ones((3, 3))
        z = np.zeros_like(risk)
        z[1, 1] = 10
        for limit, length in [(0.08, math.sqrt(2) * 200), (0.10, 200), (0.12, 200)]:
            r = calculate_route(
                risk,
                z,
                (1, 0),
                (1, 2),
                100,
                100,
                "corta",
                cost_model="scientific",
                max_abs_grade=limit,
            )
            self.assertAlmostEqual(r.distance_m, length)
        with self.assertRaises(ValueError):
            calculate_route(risk, z, (1, 0), (1, 2), 100, 100, max_abs_grade=-1)

    def test_aeb_detour(self):
        risk = np.ones((7, 7))
        z = np.zeros_like(risk)
        mask = np.zeros_like(z, dtype=bool)
        mask[3, 1:6] = True

        def run(m, p):
            return calculate_route(
                risk,
                z,
                (3, 0),
                (3, 6),
                100,
                100,
                p,
                cost_model="scientific",
                aeb_mask=m,
            )

        self.assertEqual(run(None, "conservadora").distance_m, 600)
        bypass = run(mask, "conservadora")
        self.assertGreater(bypass.distance_m, 600)
        self.assertFalse(any(mask[c] for c in bypass.path))
        self.assertEqual(run(mask, "corta").distance_m, 600)

    def test_weighted_p95(self):
        grid = {"dem": np.array([[0.0, 1.0], [0.0, 1.0]]), "xres": 1.0, "yres": 99.0}
        d = diagnostics([(0, 0), (0, 1), (1, 1)], grid)
        self.assertEqual(d["max_abs_angle_deg"], 45.0)
        self.assertEqual(d["p95_abs_angle_deg"], 0.0)
        self.assertIsNone(diagnostics([(0, 0)], grid)["max_abs_angle_deg"])

    def test_energy_units_and_stops(self):
        r = resources("science", 350, 15, 5, 20, 0.12)
        self.assertAlmostEqual(
            r["drive_kwh"], 1030 * 3.721 * (0.08 * 350 + 15) / 0.65 / 3600000
        )
        self.assertAlmostEqual(r["electric_kwh"], r["drive_kwh"] + 0.11 * 0.5 + 0.04)
        self.assertGreater(
            r["drive_kwh"], resources("science", 350, 0, 5, 20, 0.12)["drive_kwh"]
        )
        self.assertIsNone(resources("eva", 350, 15, 5, 20, 0.12)["drive_kwh"])


class APITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def post(self, points, mode="compare", **opts):
        return self.client.post(
            "/v9/routes/" + mode,
            json=dict(points=[{"row": i, "col": j} for i, j in points], **opts),
        )

    @patch("backend.app.v9_api.geology", return_value=None)
    @patch("backend.app.v9_api.data")
    def test_vehicle_is_applied(self, data, geo):
        risk = np.ones((3, 3))
        z = np.zeros_like(risk)
        z[1, 1] = 16  # 16% is about 9.09 degrees, between 8 and 12.
        data.return_value = {
            "rows": 3,
            "cols": 3,
            "risk": risk,
            "dem": z,
            "xres": 100,
            "yres": 100,
        }
        pts = [(1, 0), (1, 2)]
        for v, length in [("science", 200), ("cargo", 282.84)]:
            r = self.post(pts, vehicle=v).json()["profiles"]["corta"]
            self.assertEqual(r["stats"]["distance_m"], length)
            self.assertEqual(r["resources"]["vehicle"], v)
            self.assertIsNone(r["stats"]["geology"])
            mission = self.post(pts, "mission", profile="corta", vehicle=v).json()
            self.assertEqual(mission["path"], r["path"])
            self.assertEqual(mission["resources"], r["resources"])
        self.assertEqual(self.post(pts, vehicle="other").status_code, 422)
        self.assertEqual(
            self.post(pts, vehicle="cargo", penalize_aeb=True).status_code, 503
        )
        self.assertEqual(
            self.post(pts, vehicle="science", equipment_kg=-1).status_code, 422
        )
        z[:, 1] = 50
        self.assertEqual(self.post(pts, vehicle="cargo").status_code, 409)

    @unittest.skipUnless(DEM.exists() and RISK.exists(), "regional CTX required")
    def test_hawksbill_grid_and_stops(self):
        a, b = (494, 231), (495, 230)
        for pts, legacy in [([a, b], 0), ([b, a], 100)]:
            v9 = self.post(pts).json()["profiles"]["equilibrada"]
            self.assertEqual(v9["stats"]["risk_percent"]["2"], legacy)
            r = self.post(pts, vehicle="science").json()["profiles"]["equilibrada"]
            self.assertEqual(r["stats"]["risk_percent"]["2"], 50)
        m = self.post([a, b, a], "mission", vehicle="scout", stop_minutes=17).json()
        self.assertEqual(m["resources"]["science_min"], 17)
        self.assertEqual(m["time_model"]["assumed_speed_m_min"], 50)
        self.assertEqual(m["stats"]["risk_percent"]["2"], 50)

    @unittest.skipUnless(
        (MAPS / "jezero_geology_ctx_v9.geojson").exists(), "export required"
    )
    def test_geology_export(self):
        g = geology()
        self.assertEqual(len(g.labels) - 1, 14)
        self.assertEqual(g.ids.shape, (1014, 892))
        self.assertGreater(g.aeb.sum(), 0)
        self.assertTrue(g.aeb[g.ids == g.labels.index("Aeb")].all())
        self.assertFalse(g.ids[371, 563])
