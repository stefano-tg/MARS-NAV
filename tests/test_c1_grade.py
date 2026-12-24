"""Synthetic checks for C1. Gradients are rise/run, never degrees."""
from math import hypot
import unittest

import numpy as np

from backend.app.routing.engine import calculate_route, compare_profiles


MODELS = ("v9", "grade_matched", "grade_guide")
PROFILES = ("corta", "equilibrada", "conservadora")


def ramp(dx, cells, profile, model, grade=0.1):
    z = (np.arange(cells + 1) * (grade * dx))[None, :]
    return calculate_route(np.ones_like(z, dtype=np.uint8), z, (0, 0),
                           (0, cells), dx, dx, profile, cost_model=model)


class TestGrade(unittest.TestCase):
    def test_v9_reproduces_scale_bias(self):
        for dx, factor in [(20, 1.4), (100, 3.0)]:
            result = ramp(dx, 100 // dx, "equilibrada", "v9")
            self.assertAlmostEqual(result.total_cost / result.distance_m, factor)

    def test_same_physical_ramp(self):
        # Same 100 m horizontal run and 10 m rise at all resolutions.
        for profile in PROFILES[1:]:
            for model in MODELS[1:]:
                expected = 3.0 if model == "grade_matched" else (
                    1.6 if profile == "equilibrada" else 1 + 10 * 0.1 ** 1.2)
                for dx in (10, 20, 100):
                    with self.subTest(profile=profile, model=model, dx=dx):
                        result = ramp(dx, 100 // dx, profile, model)
                        self.assertAlmostEqual(result.distance_m, 100)
                        self.assertAlmostEqual(result.ascent_m, 10)
                        self.assertAlmostEqual(result.total_cost, 100 * expected)

    def test_guide_eight_percent(self):
        for dx in (10, 100):
            result = ramp(dx, 5, "equilibrada", "grade_guide", 0.08)
            self.assertAlmostEqual(result.total_cost / result.distance_m, 1.48)

    def test_equal_directional_grade_on_rectangular_grid(self):
        # 60 x 80 m gives a 100 m diagonal. Compare two ramps with
        # equal directional grades, not two headings on one tilted plane.
        for profile in PROFILES[1:]:
            for model in MODELS[1:]:
                card = ramp(60, 1, profile, model)
                z = np.array([[0., 3.6], [6.4, 10.]])
                diag = calculate_route(np.ones((2, 2)), z, (0, 0), (1, 1),
                                       60., 80., profile, cost_model=model)
                self.assertEqual(diag.path, [(0, 0), (1, 1)])
                self.assertAlmostEqual(diag.total_cost / 100., card.total_cost / 60.)

    def test_descent_and_flat_are_controls(self):
        for model in MODELS:
            for profile in PROFILES:
                for grade in (-0.1, 0.):
                    self.assertEqual(ramp(20, 5, profile, model, grade).total_cost, 100.)

    def test_shortest_and_default_and_compare(self):
        args = (np.array([[1, 2]]), np.array([[0., 2.]]), (0, 0), (0, 1))
        default = compare_profiles(*args, pixel_size=20)
        self.assertEqual(default, compare_profiles(*args, pixel_size=20, cost_model="v9"))
        for model, factor in zip(MODELS, (1.4, 3.0, 1.6)):
            routes = compare_profiles(*args, pixel_size=20, cost_model=model)
            self.assertEqual(routes["corta"]["stats"]["total_cost"], 20)
            self.assertAlmostEqual(routes["equilibrada"]["stats"]["total_cost"], 40 * factor)

    def test_invalid_model_rejected(self):
        with self.assertRaises(ValueError):
            ramp(100, 1, "corta", "typo")

    def test_optimality_against_independent_dijkstra(self):
        # Exhaustive selection of the next node, no heap and no heuristic.
        z = np.array([[0., 2., 9., 11.], [-3., 2., 7., 9.], [1., -1., 0., 4.]])
        risk = np.array([[1, 2, 1, 1], [1, 4, 1, 2], [1, 3, 1, 1]])
        for model in MODELS:
            for profile, weights in zip(PROFILES, [(1, 1, 1), (1, 2, 5), (1, 3, 8)]):
                for a, b in [((0, 0), (2, 3)), ((2, 3), (0, 0))]:
                    nodes = {x for x in np.ndindex(z.shape) if risk[x] != 4}
                    dist = {x: float("inf") for x in nodes}
                    dist[a] = 0.
                    while nodes:
                        u = min(nodes, key=dist.get)
                        nodes.remove(u)
                        for v in nodes:
                            dr, dc = v[0]-u[0], v[1]-u[1]
                            if max(abs(dr), abs(dc)) > 1:
                                continue
                            if 4 in (risk[u[0], v[1]], risk[v[0], u[1]]):
                                continue
                            d = hypot(30*dr, 20*dc)
                            up = max(float(z[v]-z[u]), 0.)
                            penalty = up / 5
                            if model == "grade_matched":
                                penalty = 20 * up / d
                            if model == "grade_guide":
                                penalty = (6 * up/d if profile == "equilibrada"
                                           else 10 * (up/d)**1.2)
                            w = weights[risk[v]-1]
                            edge = d if profile == "corta" else d*w*(1+penalty)
                            self.assertGreaterEqual(edge, d)
                            dist[v] = min(dist[v], dist[u]+edge)
                    result = calculate_route(risk, z, a, b, 20, 30, profile, cost_model=model)
                    self.assertAlmostEqual(result.total_cost, dist[b])


if __name__ == "__main__":
    unittest.main()
