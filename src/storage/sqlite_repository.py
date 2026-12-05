"""SQLite persistence for warehouse configurations and benchmark results."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.warehouse.grid import FREE, OBSTACLE, PICKUP, SHELF, START, WarehouseGrid


class SQLiteRepository:
    """Stores warehouse configurations and benchmark records in SQLite."""

    def __init__(self, database_path="data/routewise.db"):
        self.database_path = Path(database_path)
        if str(self.database_path) != ":memory:":
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    def save_warehouse(self, name, grid):
        if not name or not name.strip():
            raise ValueError("Warehouse name cannot be empty.")
        if not isinstance(grid, WarehouseGrid):
            raise TypeError("grid must be a WarehouseGrid.")
        if grid.start is None:
            raise ValueError("Warehouse must have a start location before saving.")

        payload = {
            "rows": grid.rows,
            "columns": grid.columns,
            "cells": grid.cells,
            "start": list(grid.start),
            "extra_robot_starts": grid.extra_robot_starts,
            "pickups": [
                [item_id, row, column]
                for item_id, row, column in grid.pickups
            ],
        }
        updated_at = datetime.now(timezone.utc).isoformat()
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO warehouses (name, payload_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (name.strip(), json.dumps(payload), updated_at),
            )

    def load_warehouse(self, name):
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload_json FROM warehouses WHERE name = ?",
                (name,),
            ).fetchone()

        if row is None:
            raise KeyError("Unknown warehouse configuration: " + str(name))
        return self._deserialize_warehouse(row[0])

    def list_warehouses(self):
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT name FROM warehouses ORDER BY name"
            ).fetchall()
        return [row[0] for row in rows]

    def save_benchmark(
        self,
        algorithm,
        rows,
        columns,
        pickup_count,
        execution_time_ms,
        distance,
        explored_nodes=None,
        improvement_percent=None,
        scenario_name="manual",
        repetitions=1,
    ):
        if not algorithm:
            raise ValueError("Algorithm name cannot be empty.")
        if not scenario_name or not scenario_name.strip():
            raise ValueError("Scenario name cannot be empty.")
        if rows <= 0 or columns <= 0 or pickup_count < 0:
            raise ValueError("Grid dimensions must be positive and pickups non-negative.")
        if repetitions <= 0:
            raise ValueError("Repetitions must be positive.")
        if execution_time_ms < 0:
            raise ValueError("Execution time cannot be negative.")
        if distance < 0:
            raise ValueError("Distance cannot be negative.")
        if explored_nodes is not None and explored_nodes < 0:
            raise ValueError("Explored node count cannot be negative.")

        created_at = datetime.now(timezone.utc).isoformat()
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO benchmarks (
                    algorithm, rows, columns, pickup_count, execution_time_ms,
                    distance, explored_nodes, improvement_percent, created_at,
                    scenario_name, repetitions
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    algorithm,
                    rows,
                    columns,
                    pickup_count,
                    execution_time_ms,
                    distance,
                    explored_nodes,
                    improvement_percent,
                    created_at,
                    scenario_name.strip(),
                    repetitions,
                ),
            )
            return cursor.lastrowid

    def list_benchmarks(self, limit=100):
        if limit <= 0:
            raise ValueError("Limit must be positive.")
        with self._connection() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT id, algorithm, rows, columns, pickup_count,
                       execution_time_ms, distance, explored_nodes,
                       improvement_percent, created_at, scenario_name,
                       repetitions
                FROM benchmarks
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def _connect(self):
        return sqlite3.connect(str(self.database_path))

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize_schema(self):
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS warehouses (
                    name TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS benchmarks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    algorithm TEXT NOT NULL,
                    rows INTEGER NOT NULL,
                    columns INTEGER NOT NULL,
                    pickup_count INTEGER NOT NULL,
                    execution_time_ms REAL NOT NULL,
                    distance REAL NOT NULL,
                    explored_nodes INTEGER,
                    improvement_percent REAL,
                    created_at TEXT NOT NULL,
                    scenario_name TEXT NOT NULL DEFAULT 'manual',
                    repetitions INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            benchmark_columns = {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info(benchmarks)"
                ).fetchall()
            }
            if "scenario_name" not in benchmark_columns:
                connection.execute(
                    """
                    ALTER TABLE benchmarks
                    ADD COLUMN scenario_name TEXT NOT NULL DEFAULT 'manual'
                    """
                )
            if "repetitions" not in benchmark_columns:
                connection.execute(
                    """
                    ALTER TABLE benchmarks
                    ADD COLUMN repetitions INTEGER NOT NULL DEFAULT 1
                    """
                )

    @staticmethod
    def _deserialize_warehouse(payload_json):
        payload = json.loads(payload_json)
        rows = payload["rows"]
        columns = payload["columns"]
        cells = payload["cells"]
        if len(cells) != rows or any(len(row) != columns for row in cells):
            raise ValueError("Stored warehouse layout dimensions are invalid.")
        valid_cells = (FREE, SHELF, OBSTACLE, PICKUP, START)
        if any(cell not in valid_cells for row in cells for cell in row):
            raise ValueError("Stored warehouse contains an invalid cell value.")

        grid = WarehouseGrid(rows, columns)
        for row in range(rows):
            for column in range(columns):
                if cells[row][column] == SHELF:
                    grid.cells[row][column] = SHELF
                elif cells[row][column] == OBSTACLE:
                    grid.cells[row][column] = OBSTACLE

        start_row, start_column = payload["start"]
        grid.set_start(start_row, start_column)
        grid.set_robot_starts(payload.get("extra_robot_starts", ()))
        for item_id, row, column in payload["pickups"]:
            grid.add_pickup(item_id, row, column)
        return grid
