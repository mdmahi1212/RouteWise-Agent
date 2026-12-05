"""Interactive 3D warehouse visualization with raised shelves and a robot."""

import plotly.graph_objects as go

from src.warehouse.grid import FREE, OBSTACLE, PICKUP, SHELF, START


FLOOR_COLORS = {
    FREE: "#e5edf5",
    SHELF: "#64748b",
    OBSTACLE: "#ef4444",
    PICKUP: "#f6bd60",
    START: "#3a86ff",
}


def _append_box(vertices, faces, colors, bounds, color):
    x0, y0, z0, x1, y1, z1 = bounds
    offset = len(vertices)
    vertices.extend(
        [
            (x0, y0, z0),
            (x1, y0, z0),
            (x1, y1, z0),
            (x0, y1, z0),
            (x0, y0, z1),
            (x1, y0, z1),
            (x1, y1, z1),
            (x0, y1, z1),
        ]
    )
    box_faces = (
        (0, 1, 2), (0, 2, 3),
        (4, 6, 5), (4, 7, 6),
        (0, 4, 5), (0, 5, 1),
        (1, 5, 6), (1, 6, 2),
        (2, 6, 7), (2, 7, 3),
        (3, 7, 4), (3, 4, 0),
    )
    faces.extend(
        (offset + a, offset + b, offset + c)
        for a, b, c in box_faces
    )
    colors.extend([color] * len(box_faces))


def _add_mesh(figure, vertices, faces, colors, name, showlegend=False):
    if not faces:
        return
    figure.add_trace(
        go.Mesh3d(
            x=[point[0] for point in vertices],
            y=[point[1] for point in vertices],
            z=[point[2] for point in vertices],
            i=[face[0] for face in faces],
            j=[face[1] for face in faces],
            k=[face[2] for face in faces],
            facecolor=colors,
            flatshading=True,
            lighting={
                "ambient": 0.55,
                "diffuse": 0.75,
                "specular": 0.18,
                "roughness": 0.75,
            },
            name=name,
            showlegend=showlegend,
            hoverinfo="skip",
        )
    )


def _cell_world(row, column, rows):
    return column + 0.5, rows - row - 0.5


def create_warehouse_3d_figure(
    grid,
    robot_position,
    route,
    route_cursor=0,
):
    figure = go.Figure()
    floor_vertices = []
    floor_faces = []
    floor_colors = []

    for row in range(grid.rows):
        for column in range(grid.columns):
            x0 = column
            x1 = column + 1
            y0 = grid.rows - row - 1
            y1 = grid.rows - row
            offset = len(floor_vertices)
            floor_vertices.extend(
                [
                    (x0, y0, 0),
                    (x1, y0, 0),
                    (x1, y1, 0),
                    (x0, y1, 0),
                ]
            )
            floor_faces.extend(
                [
                    (offset, offset + 1, offset + 2),
                    (offset, offset + 2, offset + 3),
                ]
            )
            floor_colors.extend([FLOOR_COLORS[grid.cells[row][column]]] * 2)

    _add_mesh(figure, floor_vertices, floor_faces, floor_colors, "Warehouse floor")

    _add_warehouse_structure(figure, grid)

    grid_x = []
    grid_y = []
    grid_z = []
    for column in range(grid.columns + 1):
        grid_x.extend([column, column, None])
        grid_y.extend([0, grid.rows, None])
        grid_z.extend([0.015, 0.015, None])
    for row in range(grid.rows + 1):
        y = row
        grid_x.extend([0, grid.columns, None])
        grid_y.extend([y, y, None])
        grid_z.extend([0.015, 0.015, None])
    figure.add_trace(
        go.Scatter3d(
            x=grid_x,
            y=grid_y,
            z=grid_z,
            mode="lines",
            line={"color": "#a7b8c8", "width": 1},
            name="Aisle grid",
            hoverinfo="skip",
            showlegend=False,
        )
    )

    if route:
        traversed = route[: max(route_cursor + 1, 1)]
        if len(traversed) > 1:
            figure.add_trace(
                _route_trace(
                    traversed,
                    grid.rows,
                    "Completed path",
                    "#0e7490",
                    "solid",
                )
            )
        remaining = route[route_cursor:]
        if len(remaining) > 1:
            figure.add_trace(
                _route_trace(
                    remaining,
                    grid.rows,
                    "Planned path",
                    "#06b6d4",
                    "dash",
                )
            )

    if grid.start is not None:
        start_x, start_y = _cell_world(*grid.start, grid.rows)
        home_x = max(grid.start[1] + 0.1, start_x - 0.38)
        home_y = max(grid.rows - grid.start[0] - 0.9, start_y - 0.38)
        figure.add_trace(
            go.Scatter3d(
                x=[home_x],
                y=[home_y],
                z=[0.06],
                mode="markers+text",
                name="Start",
                text=["HOME"],
                textposition="bottom center",
                marker={
                    "size": 6,
                    "color": "#2563eb",
                    "symbol": "diamond",
                    "line": {"color": "white", "width": 1},
                },
                hovertemplate="Start station<extra></extra>",
            )
        )

    if grid.pickups:
        pickup_x = []
        pickup_y = []
        pickup_labels = []
        for item_id, row, column in grid.pickups:
            x, y = _cell_world(row, column, grid.rows)
            pickup_x.append(x)
            pickup_y.append(y)
            pickup_labels.append(str(item_id))
        figure.add_trace(
            go.Scatter3d(
                x=pickup_x,
                y=pickup_y,
                z=[0.2] * len(pickup_x),
                mode="markers+text",
                name="Pickups",
                text=pickup_labels,
                textposition="top center",
                marker={
                    "size": 7,
                    "color": "#f59e0b",
                    "symbol": "diamond",
                    "line": {"color": "#fff7ed", "width": 1},
                },
                hovertemplate="Pickup %{text}<extra></extra>",
            )
        )

    if robot_position is not None:
        _add_robot_model(figure, grid.rows, robot_position)

    figure.update_layout(
        height=700,
        margin={"l": 0, "r": 0, "t": 20, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        scene={
            "xaxis": {
                "title": "Column", "backgroundcolor": "#f7fafc", "gridcolor": "#d4dde6",
                "range": [0, grid.columns], "dtick": max(1, grid.columns // 10),
            },
            "yaxis": {
                "title": "Row", "backgroundcolor": "#f7fafc", "gridcolor": "#d4dde6",
                "range": [0, grid.rows], "dtick": max(1, grid.rows // 10),
            },
            "zaxis": {
                "backgroundcolor": "#f7fafc", "gridcolor": "#e2e8f0",
                "range": [0, 2], "showticklabels": False,
            },
            "aspectmode": "manual",
            "aspectratio": {"x": 1, "y": 1, "z": 0.35},
            "camera": {"eye": {"x": 1.55, "y": 1.7, "z": 1.25}},
            "dragmode": "orbit",
        },
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "x": 0,
        },
    )
    return figure



def _add_warehouse_structure(figure, grid):
    fixtures = ([], [], [])
    for row, cells in enumerate(grid.cells):
        for column, cell in enumerate(cells):
            y = grid.rows - row - 1
            if cell == OBSTACLE:
                _append_box(
                    *fixtures, (column + .08, y + .08, 0, column + .92, y + .92, .72),
                    "#b93838",
                )
            elif cell == SHELF:
                for offset in (.18, .72):
                    _append_box(
                        *fixtures, (column + offset, y + .14, 0, column + offset + .1, y + .86, 1.55),
                        "#38546a",
                    )
                for height in (.32, .82, 1.32):
                    _append_box(
                        *fixtures, (column + .18, y + .14, height, column + .82, y + .86, height + .09),
                        "#83a3b8",
                    )
    _add_mesh(figure, *fixtures, "Shelves and obstacles", showlegend=True)


def _add_robot_model(figure, rows, position):
    x, y = _cell_world(*position, rows)
    body = ([], [], [])
    _append_box(*body, (x - .3, y - .3, .08, x + .3, y + .3, .56), "#f97316")
    for offset in (-.36, .26):
        _append_box(*body, (x + offset, y - .22, .1, x + offset + .1, y + .22, .34), "#1e293b")
    _append_box(*body, (x - .17, y - .17, .56, x + .17, y + .17, .76), "#0f172a")
    _add_mesh(figure, *body, "Robot", showlegend=True)
    figure.add_trace(go.Scatter3d(
        x=[x], y=[y], z=[.82], mode="text", text=["ROBOT"], textposition="top center",
        textfont={"color": "#c2410c", "size": 11}, showlegend=False,
        hovertemplate="Robot position<extra></extra>",
    ))


def _route_trace(path, rows, name, color, dash):
    return go.Scatter3d(
        x=[column + 0.5 for _, column in path],
        y=[rows - row - 0.5 for row, _ in path],
        z=[0.12] * len(path),
        mode="lines",
        name=name,
        line={"color": color, "width": 6, "dash": dash},
        hoverinfo="skip",
    )
