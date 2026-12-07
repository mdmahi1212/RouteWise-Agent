import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.benchmark.benchmark_runner import (
    BenchmarkRunner,
    BenchmarkScenario,
)
from src.storage.sqlite_repository import SQLiteRepository


class BenchmarkRunnerTests(unittest.TestCase):
    def test_runs_comparable_algorithms_and_persists_summaries(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = SQLiteRepository(
                Path(temporary_directory) / "routewise.sqlite"
            )
            runner = BenchmarkRunner(repository)
            scenario = BenchmarkScenario(
                "test-small",
                rows=8,
                columns=8,
                pickup_count=2,
                obstacle_density=0.05,
                seed=19,
            )

            results = runner.run_scenario(scenario, repetitions=2)

            self.assertEqual(len(results), 5)
            shortest_paths = [
                result["distance"]
                for result in results
                if result["algorithm"] in ("bfs", "dijkstra", "astar")
            ]
            self.assertEqual(shortest_paths, [shortest_paths[0]] * 3)
            route_distances = {
                result["algorithm"]: result["distance"]
                for result in results
                if result["algorithm"].startswith("nearest_neighbor")
            }
            self.assertLessEqual(
                route_distances["nearest_neighbor+2opt+astar"],
                route_distances["nearest_neighbor+astar"],
            )

            stored = repository.list_benchmarks(limit=10)
            self.assertEqual(len(stored), 5)
            self.assertTrue(
                all(record["scenario_name"] == "test-small" for record in stored)
            )
            self.assertTrue(all(record["repetitions"] == 2 for record in stored))

    def test_rejects_non_positive_repetition_count(self):
        runner = BenchmarkRunner()
        scenario = BenchmarkScenario("small", 5, 5, 1)

        with self.assertRaises(ValueError):
            runner.run_scenario(scenario, repetitions=0)

    def test_same_seed_generates_same_layout(self):
        scenario = BenchmarkScenario("deterministic", 10, 10, 3, 0.1, 21)
        first = BenchmarkRunner._build_connected_grid(scenario)
        second = BenchmarkRunner._build_connected_grid(scenario)

        self.assertEqual(first.cells, second.cells)
        self.assertEqual(first.pickups, second.pickups)


class BenchmarkSchemaMigrationTests(unittest.TestCase):
    def test_adds_scenario_columns_to_existing_database(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "legacy.sqlite"
            connection = sqlite3.connect(database_path)
            try:
                connection.execute(
                    """
                    CREATE TABLE benchmarks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        algorithm TEXT NOT NULL,
                        rows INTEGER NOT NULL,
                        columns INTEGER NOT NULL,
                        pickup_count INTEGER NOT NULL,
                        execution_time_ms REAL NOT NULL,
                        distance REAL NOT NULL,
                        explored_nodes INTEGER,
                        improvement_percent REAL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                connection.commit()
            finally:
                connection.close()

            repository = SQLiteRepository(database_path)
            repository.save_benchmark(
                algorithm="bfs",
                rows=10,
                columns=10,
                pickup_count=1,
                execution_time_ms=0.5,
                distance=8,
                scenario_name="migrated",
                repetitions=3,
            )

            record = repository.list_benchmarks()[0]
            self.assertEqual(record["scenario_name"], "migrated")
            self.assertEqual(record["repetitions"], 3)


if __name__ == "__main__":
    unittest.main()
