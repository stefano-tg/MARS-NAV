import unittest

import numpy as np

from backend.app.routing.engine import calculate_route


class TestRouting(unittest.TestCase):
    def test_shortest_on_flat_grid(self):
        risk = np.ones((8, 8), dtype=np.uint8)
        dem = np.zeros((8, 8), dtype=np.float32)
        result = calculate_route(risk, dem, (0, 0), (3, 4), 1.0, 1.0, "corta")
        # 3 diagonales y 1 horizontal: longitud optima en cuadrícula de 8 vecinos.
        self.assertAlmostEqual(result.distance_m, 3 * np.sqrt(2) + 1)

    def test_no_diagonal_through_blocked_corner(self):
        risk = np.array([[1, 4], [4, 1]], dtype=np.uint8)
        dem = np.zeros((2, 2), dtype=np.float32)
        with self.assertRaises(RuntimeError):
            calculate_route(risk, dem, (0, 0), (1, 1), 1.0, 1.0, "corta")

    def test_no_corner_cutting_one_side_blocked(self):
        risk = np.array([[1, 4], [1, 1]], dtype=np.uint8)
        dem = np.zeros((2, 2), dtype=np.float32)
        result = calculate_route(risk, dem, (0, 0), (1, 1), 1.0, 1.0, "corta")
        self.assertEqual(result.path, [(0, 0), (1, 0), (1, 1)])
        self.assertAlmostEqual(result.distance_m, 2.0)

    def test_percentages_weighted_by_distance(self):
        risk = np.array([[1, 2], [1, 1]], dtype=np.uint8)
        dem = np.zeros((2, 2), dtype=np.float32)
        result = calculate_route(risk, dem, (0, 0), (0, 1), 2.0, 1.0, "corta")
        self.assertAlmostEqual(result.distance_m, 2)
        self.assertAlmostEqual(result.risk_percent[2], 100.0)
        self.assertAlmostEqual(sum(result.risk_percent.values()), 100)

    def test_invalid_start_is_rejected(self):
        risk = np.array([[4, 1], [1, 1]], dtype=np.uint8)
        dem = np.zeros((2, 2), dtype=np.float32)
        with self.assertRaises(ValueError):
            calculate_route(risk, dem, (0, 0), (1, 1), 1.0, 1.0, "corta")

    def test_invalid_dem_is_blocked(self):
        risk = np.ones((2, 2), dtype=np.uint8)
        dem = np.array([[0, np.nan], [np.nan, 0]], dtype=np.float32)
        with self.assertRaises(RuntimeError):
            calculate_route(risk, dem, (0, 0), (1, 1), 1.0, 1.0, "corta")

    def test_single_point(self):
        risk = np.ones((2, 2), dtype=np.uint8)
        dem = np.zeros((2, 2), dtype=np.float32)
        result = calculate_route(risk, dem, (1, 1), (1, 1), 1.0, 1.0)
        self.assertEqual(result.distance_m, 0)
        self.assertEqual(result.path, [(1, 1)])


if __name__ == "__main__":
    unittest.main()
