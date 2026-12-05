"""Main Streamlit dashboard and simulation controls."""

import os
from copy import deepcopy
from math import ceil
from pathlib import Path
from time import sleep

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from openai import OpenAIError

from src.ai.assistant import (
    AssistantConfigurationError,
    AssistantImage,
    MAX_IMAGE_SIZE_BYTES,
    MAX_IMAGE_UPLOADS,
    SUPPORTED_IMAGE_MIME_TYPES,
    create_assistant,
)
from src.benchmark.benchmark_runner import (
    DEFAULT_SCENARIOS,
    BenchmarkRunner,
)
from src.services.simulation_controller import (
    RoutePlanningError,
    SimulationController,
)
from src.services.fleet_controller import FleetController
from src.storage.sqlite_repository import SQLiteRepository
from src.warehouse.grid import OBSTACLE, WarehouseGrid
from src.visualization.warehouse_view import create_warehouse_figure
from src.visualization.warehouse_3d_view import create_warehouse_3d_figure
from ui.styles import apply_custom_styles


MAX_SIMULATION_FRAMES = 100
SIMULATION_FRAME_DELAY_SECONDS = 0.18


@st.cache_resource
def _repository():
    database_path = Path(__file__).resolve().parents[1] / "data" / "routewise.db"
    return SQLiteRepository(database_path)


def _new_simulation(rows=20, columns=20, start_row=0, start_column=0):
    grid = WarehouseGrid(rows, columns)
    grid.set_start(start_row, start_column)
    _set_simulation(grid)


def _set_simulation(grid):
    controller_type = FleetController if grid.extra_robot_starts else SimulationController
    st.session_state.grid = grid
    st.session_state.controller = controller_type(
        grid,
        repository=_repository(),
    )
    st.session_state.last_plan_result = None


def _create_demo_grid():
    grid = WarehouseGrid(20, 20)
    grid.set_start(0, 0)
    for row in range(2, 18):
        if row in (6, 12):
            continue
        for column in (5, 10, 15):
            grid.add_shelf(row, column)
    grid.add_pickup("A-104", 3, 3)
    grid.add_pickup("B-218", 9, 8)
    grid.add_pickup("C-307", 16, 18)
    return grid


def _ensure_simulation():
    if "grid" not in st.session_state or "controller" not in st.session_state:
        grid = _create_demo_grid()
        _set_simulation(grid)


def _render_warehouse_setup():
    with st.sidebar.expander("Warehouse and robots", expanded=False):
        st.caption("Create a fresh grid and choose the first robot's home cell.")
        with st.form("new_warehouse_form"):
            rows = st.number_input("Rows", min_value=2, max_value=80, value=20)
            columns = st.number_input("Columns", min_value=2, max_value=80, value=20)
            start_row = st.number_input(
                "Start row",
                min_value=0,
                max_value=int(rows) - 1,
                value=0,
            )
            start_column = st.number_input(
                "Start column",
                min_value=0,
                max_value=int(columns) - 1,
                value=0,
            )
            create = st.form_submit_button("Create warehouse")

        if create:
            try:
                _new_simulation(int(rows), int(columns), int(start_row), int(start_column))
                st.success("Created a new warehouse.")
            except ValueError as error:
                st.error(str(error))

        grid = st.session_state.grid
        starts = (grid.start,) + grid.extra_robot_starts
        robot_count = st.selectbox(
            "Number of robots", (1, 2, 3), index=len(starts) - 1,
            key=f"robot_count_{id(grid)}",
        )
        with st.form("fleet_setup_form"):
            requested_starts = []
            for index in range(1, robot_count):
                if index < len(starts):
                    default_row, default_col = starts[index]
                else:
                    occupied = (grid.start, *requested_starts)
                    default_row, default_col = max(
                        (
                            (row, col)
                            for row in range(grid.rows)
                            for col in range(grid.columns)
                            if (row, col) not in occupied and grid.is_walkable(row, col)
                        ),
                        key=lambda cell: min(
                            abs(cell[0] - row) + abs(cell[1] - col) for row, col in occupied
                        ),
                        default=grid.start,
                    )
                row = st.number_input(
                    f"Robot {index + 1} start row", 0, grid.rows - 1, default_row,
                    key=f"fleet_row_{id(grid)}_{index}",
                )
                col = st.number_input(
                    f"Robot {index + 1} start column", 0, grid.columns - 1, default_col,
                    key=f"fleet_col_{id(grid)}_{index}",
                )
                requested_starts.append((row, col))
            apply_robots = st.form_submit_button("Apply robot setup")
        if apply_robots:
            try:
                if tuple(requested_starts) != grid.extra_robot_starts:
                    old_controller = st.session_state.controller
                    grid.set_robot_starts(requested_starts)
                    _set_simulation(grid)
                    st.session_state.controller.collected_item_ids = list(old_controller.collected_item_ids)
                st.success(f"Robots configured: {robot_count}.")
            except ValueError as error:
                st.error(str(error))
        st.caption(f"Active robots: {1 + len(grid.extra_robot_starts)}")


def _render_pickup_editor(grid, controller):
    with st.sidebar.expander("Pickup locations", expanded=False):
        st.caption("Use zero-based row and column coordinates.")
        with st.form("add_pickup_form", clear_on_submit=True):
            item_id = st.text_input("Item ID")
            row = st.number_input(
                "Pickup row",
                min_value=0,
                max_value=grid.rows - 1,
                value=min(1, grid.rows - 1),
            )
            column = st.number_input(
                "Pickup column",
                min_value=0,
                max_value=grid.columns - 1,
                value=min(1, grid.columns - 1),
            )
            add_pickup = st.form_submit_button("Add pickup")

        if add_pickup:
            try:
                normalized_item_id = item_id.strip()
                if not normalized_item_id:
                    raise ValueError("Item ID cannot be empty.")
                if controller.route_status in ("planned", "running"):
                    raise ValueError("Finish or replan the active route before adding a pickup.")
                grid.add_pickup(normalized_item_id, int(row), int(column))
                controller.reset_route()
                st.session_state.last_plan_result = None
                st.success("Pickup added.")
            except (ValueError, KeyError) as error:
                st.error(str(error))


def _render_obstacle_editor(grid, controller):
    with st.sidebar.expander("Shelves and obstacles", expanded=False):
        st.caption("Shelves and obstacles both block robot movement.")
        with st.form("obstacle_form"):
            structure = st.selectbox(
                "Structure",
                ("Shelf rack", "Temporary obstacle"),
            )
            operation = st.selectbox("Action", ("Place", "Remove"))
            row = st.number_input(
                "Cell row",
                min_value=0,
                max_value=grid.rows - 1,
                value=0,
            )
            column = st.number_input(
                "Cell column",
                min_value=0,
                max_value=grid.columns - 1,
                value=0,
            )
            update_structure = st.form_submit_button("Apply to cell")

        if update_structure:
            try:
                if structure == "Shelf rack" and operation == "Place":
                    result = controller.add_shelf(int(row), int(column))
                    success_text = "Shelf placed."
                elif structure == "Shelf rack":
                    result = controller.remove_shelf(int(row), int(column))
                    success_text = "Shelf removed."
                elif operation == "Place":
                    result = controller.add_obstacle(int(row), int(column))
                    success_text = "Obstacle added."
                else:
                    result = controller.remove_obstacle(int(row), int(column))
                    success_text = "Obstacle removed."
                if result is not None:
                    st.session_state.last_plan_result = result
                st.success(success_text)
            except (ValueError, RoutePlanningError) as error:
                if isinstance(error, RoutePlanningError):
                    st.session_state.last_plan_result = None
                st.error(str(error))


def _render_saved_warehouses(grid):
    repository = _repository()
    with st.sidebar.expander("Saved layouts", expanded=False):
        with st.form("save_warehouse_form", clear_on_submit=True):
            name = st.text_input("Configuration name")
            save = st.form_submit_button("Save layout")
        if save:
            try:
                repository.save_warehouse(name, grid)
                st.success("Warehouse saved.")
            except (ValueError, TypeError) as error:
                st.error(str(error))

        saved_names = repository.list_warehouses()
        if saved_names:
            with st.form("load_warehouse_form"):
                selected_name = st.selectbox("Load saved layout", saved_names)
                load = st.form_submit_button("Load layout")
            if load:
                try:
                    loaded_grid = repository.load_warehouse(selected_name)
                    _set_simulation(loaded_grid)
                    st.rerun()
                    st.success("Warehouse loaded.")
                except (KeyError, ValueError) as error:
                    st.error(str(error))
        else:
            st.caption("No saved layouts yet.")


def _render_sidebar():
    _ensure_simulation()
    st.sidebar.title("RouteWise Controls")
    st.sidebar.selectbox(
        "Pathfinding algorithm",
        ("A*", "Dijkstra", "BFS"),
        key="selected_pathfinder",
    )
    st.sidebar.checkbox(
        "Improve pickup order with 2-opt",
        key="apply_two_opt",
        value=False,
    )

    _render_warehouse_setup()
    grid = st.session_state.grid
    controller = st.session_state.controller
    _render_pickup_editor(grid, controller)
    _render_obstacle_editor(grid, controller)
    _render_saved_warehouses(grid)


def _route_status_label(controller, grid):
    if not grid.pickups and not controller.collected_item_ids:
        return "Add pickups"
    if controller.route_status == "not_planned":
        return "Ready to plan"
    labels = {
        "planned": "Planned",
        "running": "In progress",
        "completed": "Tour complete",
        "unreachable": "No valid route",
        "invalidated": "Route needs replanning",
    }
    return labels.get(controller.route_status, controller.route_status.title())


def _create_simulation_figure(grid, controller, view_mode):
    three_d = view_mode == "3D Warehouse"
    create_figure = create_warehouse_3d_figure if three_d else create_warehouse_figure
    if not isinstance(controller, FleetController):
        return create_figure(grid, controller.robot_position, controller.route, controller.route_cursor)

    figure = create_figure(grid, None, [])
    trace_type = go.Scatter3d if three_d else go.Scatter

    def coordinates(cells, height):
        if three_d:
            return {
                "x": [col + 0.5 for _, col in cells],
                "y": [grid.rows - row - 0.5 for row, _ in cells],
                "z": [height] * len(cells),
            }
        return {"x": [col for _, col in cells], "y": [row for row, _ in cells]}

    colors = ("#c2410c", "#0369a1", "#7e22ce") if three_d else ("#1d4ed8", "#08796e", "#7e22ce")
    for index, (position, route, home, color) in enumerate(
        zip(controller.positions, controller.routes, controller.homes, colors), 1
    ):
        name = f"Robot {index}"
        cursor = min(controller.route_cursor, len(route) - 1)
        for cells, dash in ((route[:cursor + 1], "solid"), (route[cursor:], "dot" if three_d else "dash")):
            if len(cells) > 1:
                figure.add_trace(trace_type(
                    **coordinates(cells, 0.14 + 0.05 * index), mode="lines",
                    line={"color": color, "width": 4, "dash": dash},
                    legendgroup=name, showlegend=False, hoverinfo="skip",
                ))
        figure.add_trace(trace_type(
            **coordinates((home,), 0.06), mode="markers",
            marker={"color": color, "symbol": "square-open", "size": 9},
            legendgroup=name, showlegend=False, hovertext=f"{name} home {home}",
            hoverinfo="text",
        ))
        if three_d:
            figure.add_trace(trace_type(
                **coordinates((position,), 0.55), mode="markers+text", name=name,
                marker={"color": color, "size": 9, "line": {"color": "#ffffff", "width": 1}},
                text=[f"R{index}"], textposition="top center", legendgroup=name,
                hovertext=f"{name} at {position}", hoverinfo="text",
            ))
        else:
            figure.add_trace(trace_type(
                **coordinates((position,), 0.55), mode="markers+text", name=name,
                marker={"color": color, "size": 21, "symbol": "square",
                        "line": {"color": "#ffffff", "width": 2}},
                text=[f"R{index}"], textposition="middle center",
                textfont={"color": "white", "size": 9}, legendgroup=name,
                hovertext=f"{name} at {position}", hoverinfo="text",
            ))
    return figure


def _render_simulation():
    grid = st.session_state.grid
    controller = st.session_state.controller
    fleet = isinstance(controller, FleetController)

    st.markdown(
        """
        <div class="rw-hero">
            <div class="eyebrow">Warehouse autonomy · route planning</div>
            <h1>RouteWise <span>Agent</span></h1>
            <p>Design an aisle layout, plan efficient pickup tours, and watch the robot navigate.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    metric_columns = st.columns(4)
    metric_columns[0].metric("Warehouse", f"{grid.rows} x {grid.columns}")
    robot_metric = metric_columns[1].empty()
    pickup_metric = metric_columns[2].empty()
    route_metric = metric_columns[3].empty()

    def update_status_metrics():
        current_status = controller.get_status()
        if fleet:
            robot_metric.metric("Robots", len(controller.positions))
        else:
            row, col = current_status["robot_position"]
            robot_metric.metric("Robot position", f"{row}, {col}")
        pickup_metric.metric("Remaining pickups", len(grid.pickups))
        route_metric.metric("Route status", _route_status_label(controller, grid))

    control_columns = st.columns([1, 1, 2])
    with control_columns[0]:
        if st.button(
            "Plan route",
            type="primary",
            width="stretch",
            key="plan_route",
        ):
            algorithm = st.session_state.selected_pathfinder.lower().replace("*", "star")
            try:
                result = controller.plan_route(
                    algorithm,
                    optimize=st.session_state.apply_two_opt,
                )
                st.session_state.last_plan_result = result
                st.success(
                    f"Route planned: {result['distance']} steps, "
                    f"{result['duration_ms']:.3f} ms."
                )
            except RoutePlanningError as error:
                st.session_state.last_plan_result = None
                st.error(str(error))

    with control_columns[1]:
        can_advance = controller.route_status in ("planned", "running")
        run_simulation = st.button(
            "Run simulation",
            disabled=not can_advance,
            width="stretch",
            key="run_simulation",
        )

    with control_columns[2]:
        st.caption(
            "Robots move together and wait or detour to avoid collisions."
            if fleet else
            "Plan a route, then watch the robot travel cell by cell. "
            "Changing a blocked cell replans an active route."
        )
    update_status_metrics()

    view_mode = st.radio(
        "Warehouse view",
        ("2D Map", "3D Warehouse"),
        horizontal=True,
        key="warehouse_view_mode",
    )
    if view_mode == "3D Warehouse":
        st.caption("Drag to rotate · scroll to zoom · use the sidebar to edit cells.")
    else:
        st.caption("Drag to pan or scroll to zoom. Hover over a tile to see its coordinates.")

    figure_placeholder = st.empty()
    figure_placeholder.plotly_chart(
        _create_simulation_figure(grid, controller, view_mode),
        width="stretch",
        config={"scrollZoom": True},
    )

    if run_simulation:
        end_tick = controller.makespan if fleet else len(controller.route) - 1
        total_steps = end_tick - controller.route_cursor
        if total_steps > 0:
            frame_interval = max(1, ceil(total_steps / MAX_SIMULATION_FRAMES))
            progress_placeholder = st.empty()
            completed_steps = 0
            last_rendered_cursor = controller.route_cursor
            simulation_error = None

            while controller.route_status in ("planned", "running"):
                try:
                    controller.advance_robot()
                except (RoutePlanningError, RuntimeError) as error:
                    simulation_error = error
                    break

                completed_steps += 1
                should_render = (
                    completed_steps % frame_interval == 0
                    or controller.route_status == "completed"
                )
                if should_render:
                    figure_placeholder.plotly_chart(
                        _create_simulation_figure(grid, controller, view_mode),
                        width="stretch",
                        config={"scrollZoom": True},
                    )
                    update_status_metrics()
                    progress_placeholder.progress(
                        int(completed_steps / total_steps * 100),
                        text=(
                            f"Simulation · tick {completed_steps} "
                            f"of {total_steps}"
                        ),
                    )
                    last_rendered_cursor = controller.route_cursor
                    if controller.route_status != "completed":
                        sleep(SIMULATION_FRAME_DELAY_SECONDS)

            if controller.route_cursor != last_rendered_cursor:
                figure_placeholder.plotly_chart(
                    _create_simulation_figure(grid, controller, view_mode),
                    width="stretch",
                    config={"scrollZoom": True},
                )
            update_status_metrics()
            progress_placeholder.empty()
            if simulation_error is not None:
                st.error("Simulation stopped: " + str(simulation_error))

    if not grid.pickups and not controller.collected_item_ids:
        st.info(
            "Getting started: open **Pickup locations** in the sidebar, "
            "add at least one item, then select **Plan route**."
        )

    result = st.session_state.get("last_plan_result")
    if result:
        st.subheader("Route summary")
        summary_columns = st.columns(3)
        if fleet:
            summary_columns[0].metric("All robots finish in", f"{result['makespan']} ticks")
            summary_columns[1].metric("Total distance", f"{result['distance']} steps")
        else:
            summary_columns[0].metric(
                "Pickup order", " → ".join(result["item_order"]) or "No pickups",
            )
            summary_columns[1].metric("Distance", f"{result['distance']} steps")
        summary_columns[2].metric("Planning time", f"{result['duration_ms']:.3f} ms")
        if fleet:
            st.dataframe(
                [
                    {"Robot": robot["robot"], "Assigned stop order": " → ".join(robot["pickups"]) or "—",
                     "Steps": robot["steps"], "Wait ticks": robot["waits"],
                     "Finish tick": robot["finish_tick"]}
                    for robot in result["robots"]
                ],
                hide_index=True,
                width="stretch",
            )
        if result["optimized"]:
            st.caption(
                ("2-opt reduced estimated distance before traffic scheduling by " if fleet
                 else "2-opt reduced the planned distance by ")
                + f"{result['improvement_percent']:.2f}%."
            )
        if controller.collected_item_ids:
            st.write(
                "Collected items:",
                ", ".join(controller.collected_item_ids),
            )


def _render_fleet_comparison():
    grid = st.session_state.grid
    with st.expander("Compare robot counts"):
        if not grid.extra_robot_starts:
            st.caption("Apply a two- or three-robot setup to compare fleet sizes.")
            return
        st.caption("Compare the remaining pickups on this layout, starting each robot at its home.")
        if not st.button("Compare robot counts", disabled=not grid.pickups):
            return
        pathfinder = st.session_state.selected_pathfinder.lower().replace("*", "star")
        rows = []
        for count in range(1, len(grid.extra_robot_starts) + 2):
            comparison_grid = deepcopy(grid)
            comparison_grid.set_robot_starts(grid.extra_robot_starts[:count - 1])
            controller = (
                SimulationController(comparison_grid) if count == 1 else FleetController(comparison_grid)
            )
            try:
                result = controller.plan_route(pathfinder, optimize=st.session_state.apply_two_opt)
                finish_tick = controller.makespan if count > 1 else len(controller.route) - 1
                rows.append({
                    "Robots": count, "Finish tick": finish_tick,
                    "Total steps": result["distance"], "Result": "Scheduled",
                })
            except RoutePlanningError as error:
                rows.append({"Robots": count, "Finish tick": None, "Total steps": None, "Result": str(error)})
        st.dataframe(rows, hide_index=True, width="stretch")


def _render_benchmark_history():
    records = _repository().list_benchmarks(limit=1000)
    if not records:
        return

    frame = pd.DataFrame(records)
    with st.expander("Benchmark history and analytics"):
        st.dataframe(
            frame[
                [
                    "scenario_name",
                    "algorithm",
                    "rows",
                    "columns",
                    "pickup_count",
                    "repetitions",
                    "execution_time_ms",
                    "distance",
                    "explored_nodes",
                    "improvement_percent",
                    "created_at",
                ]
            ],
            width="stretch",
            hide_index=True,
        )

        path_algorithms = ("bfs", "dijkstra", "astar")
        path_data = frame[frame["algorithm"].isin(path_algorithms)]
        if not path_data.empty:
            path_summary = (
                path_data.groupby(
                    ["scenario_name", "rows", "algorithm"],
                    as_index=False,
                )["execution_time_ms"]
                .mean()
            )
            st.plotly_chart(
                px.line(
                    path_summary,
                    x="rows",
                    y="execution_time_ms",
                    color="algorithm",
                    markers=True,
                    hover_data=["scenario_name"],
                    title="Shortest-path runtime by warehouse size",
                    labels={
                        "rows": "Grid rows",
                        "execution_time_ms": "Mean runtime (ms)",
                    },
                ),
                width="stretch",
            )

        route_algorithms = (
            "nearest_neighbor+astar",
            "nearest_neighbor+2opt+astar",
        )
        route_data = frame[frame["algorithm"].isin(route_algorithms)]
        if not route_data.empty:
            route_summary = (
                route_data.groupby(
                    ["scenario_name", "algorithm"],
                    as_index=False,
                )["distance"]
                .mean()
            )
            st.plotly_chart(
                px.bar(
                    route_summary,
                    x="scenario_name",
                    y="distance",
                    color="algorithm",
                    barmode="group",
                    title="Pickup-route distance: Nearest Neighbor vs 2-opt",
                    labels={
                        "scenario_name": "Scenario",
                        "distance": "Route distance (grid steps)",
                    },
                ),
                width="stretch",
            )


def _render_benchmark_lab():
    with st.expander("Run algorithm benchmarks", expanded=False):
        scenario_names = [scenario.name for scenario in DEFAULT_SCENARIOS]
        selected_name = st.selectbox(
            "Benchmark scenario",
            scenario_names,
            key="benchmark_scenario",
        )
        repetitions = st.slider(
            "Repeated measurements",
            min_value=1,
            max_value=10,
            value=3,
            key="benchmark_repetitions",
        )
        if st.button("Run benchmark", key="run_benchmark"):
            scenario = next(
                scenario
                for scenario in DEFAULT_SCENARIOS
                if scenario.name == selected_name
            )
            try:
                results = BenchmarkRunner(_repository()).run_scenario(
                    scenario,
                    repetitions,
                )
                st.session_state.latest_benchmark_results = results
                st.success(
                    "Benchmark finished: "
                    + str(len(results))
                    + " algorithm summaries recorded."
                )
            except (ValueError, RuntimeError) as error:
                st.error("Benchmark failed: " + str(error))

        results = st.session_state.get("latest_benchmark_results")
        if results:
            st.dataframe(
                pd.DataFrame(results)[
                    [
                        "scenario_name",
                        "algorithm",
                        "repetitions",
                        "execution_time_ms",
                        "distance",
                        "explored_nodes",
                        "improvement_percent",
                    ]
                ],
                width="stretch",
                hide_index=True,
            )


def _assistant_context():
    grid = st.session_state.grid
    controller = st.session_state.controller
    status = controller.get_status()
    return {
        "warehouse": {"rows": grid.rows, "columns": grid.columns},
        "start": grid.start,
        "robot_position": controller.robot_position,
        "robot_positions": status.get("robot_positions", (controller.robot_position,)),
        "route_status": controller.route_status,
        "pathfinder": controller.pathfinder,
        "remaining_pickups": [
            {"id": item_id, "row": row, "column": column}
            for item_id, row, column in grid.pickups
        ],
        "collected_item_ids": controller.collected_item_ids,
        "obstacles": [
            [row, column]
            for row in range(grid.rows)
            for column in range(grid.columns)
            if grid.cells[row][column] == OBSTACLE
        ],
        "last_plan": st.session_state.get("last_plan_result"),
    }


def _action_summary(action):
    name = action["name"]
    arguments = action["arguments"]
    if name == "plan_route":
        optimization = " with 2-opt" if arguments["optimize"] else ""
        return (
            "Plan a route using "
            + arguments["pathfinder"].upper()
            + optimization
            + "."
        )
    if name == "add_obstacle":
        return (
            "Block row "
            + str(arguments["row"])
            + ", column "
            + str(arguments["column"])
            + "."
        )
    if name == "remove_obstacle":
        return (
            "Unblock row "
            + str(arguments["row"])
            + ", column "
            + str(arguments["column"])
            + "."
        )
    return "Read the current robot status."


def _execute_confirmed_action():
    action = st.session_state.pending_ai_action
    if action is None:
        return

    controller = st.session_state.controller
    arguments = action["arguments"]
    try:
        if action["name"] == "plan_route":
            result = controller.plan_route(
                arguments["pathfinder"],
                optimize=arguments["optimize"],
            )
            st.session_state.last_plan_result = result
            outcome = (
                f"Route calculated: {result['distance']} steps; "
                f"pickup order: {', '.join(result['item_order']) or 'none'}."
            )
        elif action["name"] == "add_obstacle":
            result = controller.add_obstacle(
                arguments["row"],
                arguments["column"],
            )
            if result is not None:
                st.session_state.last_plan_result = result
                outcome = (
                    "Obstacle added and the active route was replanned: "
                    + str(result["distance"])
                    + " steps."
                )
            else:
                outcome = "Obstacle added."
        elif action["name"] == "remove_obstacle":
            result = controller.remove_obstacle(
                arguments["row"],
                arguments["column"],
            )
            if result is not None:
                st.session_state.last_plan_result = result
                outcome = (
                    "Obstacle removed and the route was replanned: "
                    + str(result["distance"])
                    + " steps."
                )
            else:
                outcome = "Obstacle removed."
        else:
            raise ValueError("This assistant action is not approved.")
    except (ValueError, RoutePlanningError, RuntimeError) as error:
        if isinstance(error, RoutePlanningError):
            st.session_state.last_plan_result = None
        outcome = "Action failed: " + str(error)

    st.session_state.ai_messages.append(
        {"role": "assistant", "content": outcome}
    )
    st.session_state.pending_ai_action = None


def _prepare_uploaded_images(uploaded_files):
    if len(uploaded_files) > MAX_IMAGE_UPLOADS:
        raise ValueError(
            f"Upload no more than {MAX_IMAGE_UPLOADS} images at a time."
        )

    images = []
    for uploaded_file in uploaded_files:
        if uploaded_file.type not in SUPPORTED_IMAGE_MIME_TYPES:
            raise ValueError(
                "Use PNG, JPEG, or WEBP images only."
            )
        image_data = uploaded_file.getvalue()
        if not image_data:
            raise ValueError(f"{uploaded_file.name} is empty.")
        if len(image_data) > MAX_IMAGE_SIZE_BYTES:
            raise ValueError(
                f"{uploaded_file.name} is larger than 5 MB."
            )
        images.append(
            AssistantImage(
                name=uploaded_file.name,
                mime_type=uploaded_file.type,
                data=image_data,
            )
        )
    return images


def _render_ai_assistant():
    st.subheader("AI Assistant")
    st.caption(
        "Ask about the current simulation or request an approved operation. "
        "Route changes require confirmation."
    )
    st.caption(
        "Attach up to 3 PNG, JPEG, or WEBP images (5 MB each)."
    )
    if os.getenv("ROUTEWISE_AI_PROVIDER", "ollama").strip().lower() == "openai":
        st.caption("Images are sent to OpenAI for analysis.")
    else:
        st.caption(
            "Image questions use local Ollama by default; install Ollama and "
            "run `ollama pull qwen2.5vl:3b`."
        )
    if "ai_messages" not in st.session_state:
        st.session_state.ai_messages = []
    if "pending_ai_action" not in st.session_state:
        st.session_state.pending_ai_action = None

    for message in st.session_state.ai_messages:
        with st.chat_message(message["role"]):
            if message["content"]:
                st.markdown(message["content"])
            for image in message.get("images", []):
                st.image(image.data, caption=image.name, width=320)

    action = st.session_state.pending_ai_action
    if action is not None:
        st.info("Proposed action: " + _action_summary(action))
        confirmation_columns = st.columns(2)
        if confirmation_columns[0].button(
            "Confirm action",
            key="confirm_ai_action",
            type="primary",
        ):
            _execute_confirmed_action()
            st.rerun()
        if confirmation_columns[1].button(
            "Cancel action",
            key="cancel_ai_action",
        ):
            st.session_state.ai_messages.append(
                {"role": "assistant", "content": "Action cancelled."}
            )
            st.session_state.pending_ai_action = None
            st.rerun()

    chat_submission = st.chat_input(
        "Ask a question or attach an image",
        disabled=st.session_state.pending_ai_action is not None,
        accept_file="multiple",
        file_type=["png", "jpg", "jpeg", "webp"],
        max_upload_size=5,
    )
    if chat_submission is not None:
        if isinstance(chat_submission, str):
            prompt = chat_submission
            uploaded_files = []
        else:
            prompt = chat_submission.text
            uploaded_files = chat_submission.files

        try:
            images = _prepare_uploaded_images(uploaded_files)
            prompt = prompt.strip()
            if images and not prompt:
                prompt = "Analyze the attached image(s) and answer my question."
            if not prompt:
                raise ValueError("Enter a question or attach an image.")

            user_message = {"role": "user", "content": prompt}
            if images:
                user_message["images"] = images
            st.session_state.ai_messages.append(user_message)

            reply = create_assistant().respond(
                st.session_state.ai_messages,
                _assistant_context(),
                rows=st.session_state.grid.rows,
                columns=st.session_state.grid.columns,
            )
            if reply.action is None:
                st.session_state.ai_messages.append(
                    {"role": "assistant", "content": reply.text}
                )
            elif reply.action["name"] == "get_robot_status":
                status = st.session_state.controller.get_status()
                positions = status.get("robot_positions", (status["robot_position"],))
                response = (
                    f"Robot positions: {', '.join(map(str, positions))}. "
                    f"Route status: {status['route_status']}. "
                    f"Remaining pickups: "
                    f"{', '.join(status['remaining_item_ids']) or 'none'}."
                )
                st.session_state.ai_messages.append(
                    {"role": "assistant", "content": response}
                )
            else:
                st.session_state.pending_ai_action = reply.action
                st.session_state.ai_messages.append(
                    {
                        "role": "assistant",
                        "content": "I prepared a proposed action. Review it and confirm below.",
                    }
                )
        except (
            AssistantConfigurationError,
            OpenAIError,
            ValueError,
            RuntimeError,
        ) as error:
            st.session_state.ai_messages.append(
                {
                    "role": "assistant",
                    "content": "Assistant error: " + str(error),
                }
            )
        st.rerun()


def main():
    st.set_page_config(
        page_title="RouteWise Agent",
        page_icon="📦",
        layout="wide",
    )
    apply_custom_styles()
    _render_sidebar()
    simulation_tab, benchmark_tab, assistant_tab = st.tabs(
        ["Warehouse", "Benchmarks", "AI Assistant"]
    )
    with simulation_tab:
        _render_simulation()
    with benchmark_tab:
        st.subheader("Algorithm performance")
        st.caption(
            "Run seeded benchmark scenarios and compare computation time, "
            "explored nodes, and pickup-route distance."
        )
        _render_benchmark_lab()
        _render_fleet_comparison()
        _render_benchmark_history()
    with assistant_tab:
        _render_ai_assistant()


if __name__ == "__main__":
    main()
