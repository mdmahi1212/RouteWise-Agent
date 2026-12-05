"""Plotly visualization for a warehouse grid and planned route."""

import plotly.graph_objects as go

from src.warehouse.grid import FREE, OBSTACLE, PICKUP, SHELF, START


CELL_LABELS = {
    FREE: "Free",
    SHELF: "Shelf",
    OBSTACLE: "Obstacle",
    PICKUP: "Pickup",
    START: "Start",
}

CELL_COLORS = {
    FREE: "#ffffff",
    SHELF: "#8796ab",
    OBSTACLE: "#fbbf24",
    PICKUP: "#ffffff",
    START: "#d9f5ef",
}


def create_warehouse_figure(grid, robot_position, route, route_cursor=0):
    labels = [
        [CELL_LABELS[cell] for cell in row]
        for row in grid.cells
    ]
    colorscale = []
    for cell_type in (FREE, SHELF, OBSTACLE, PICKUP, START):
        start = cell_type / 5
        end = (cell_type + 1) / 5
        colorscale.append([start, CELL_COLORS[cell_type]])
        colorscale.append([end - 0.000001, CELL_COLORS[cell_type]])

    figure = go.Figure()
    figure.add_trace(
        go.Heatmap(
            z=grid.cells,
            x=list(range(grid.columns)),
            y=list(range(grid.rows)),
            zmin=-0.5,
            zmax=4.5,
            colorscale=colorscale,
            showscale=False,
            xgap=1,
            ygap=1,
            text=labels,
            hovertemplate="Row %{y}, column %{x}<br>%{text}<extra></extra>",
        )
    )

    for kind, segments, color in (
        (SHELF, ((-.37, -.35, .37, -.35), (-.37, -.05, .37, -.05)), "#b9c5d4"),
        (OBSTACLE, ((-.47, .05, .05, -.47), (-.47, .47, .47, -.47), (-.05, .47, .47, -.05)), "#c9212b"),
    ):
        x, y = [], []
        for row, cells in enumerate(grid.cells):
            for col, cell in enumerate(cells):
                if cell == kind:
                    for x1, y1, x2, y2 in segments:
                        x.extend((col + x1, col + x2, None))
                        y.extend((row + y1, row + y2, None))
        if x:
            figure.add_trace(go.Scatter(
                x=x, y=y, mode="lines", line={"color": color, "width": 2},
                showlegend=False, hoverinfo="skip",
            ))
            figure.add_trace(go.Scatter(
                x=[None], y=[None], mode="markers", name=CELL_LABELS[kind],
                marker={"color": CELL_COLORS[kind], "symbol": "square",
                        "line": {"color": color, "width": 1}},
                hoverinfo="skip",
            ))

    if route:
        visible_route = route[: max(route_cursor + 1, 1)]
        if len(visible_route) > 1:
            figure.add_trace(
                go.Scatter(
                    x=[column for _, column in visible_route],
                    y=[row for row, _ in visible_route],
                    mode="lines",
                    name="Traversed route",
                    line={"color": "#0d9488", "width": 4},
                    hoverinfo="skip",
                )
            )
        if len(route) > route_cursor + 1:
            remaining_route = route[route_cursor:]
            figure.add_trace(
                go.Scatter(
                    x=[column for _, column in remaining_route],
                    y=[row for row, _ in remaining_route],
                    mode="lines",
                    name="Planned route",
                    line={"color": "#2563eb", "width": 3, "dash": "dash"},
                    hoverinfo="skip",
                )
            )

    pickup_rows = []
    pickup_columns = []
    pickup_ids = []
    for item_id, row, column in grid.pickups:
        pickup_rows.append(row)
        pickup_columns.append(column)
        pickup_ids.append(str(item_id))
    if pickup_ids:
        figure.add_trace(
            go.Scatter(
                x=pickup_columns,
                y=pickup_rows,
                mode="markers+text",
                name="Pickups",
                text=pickup_ids,
                textposition="top center",
                textfont={"color": "#78350f", "size": 11},
                marker={"color": "#f59e0b", "size": 13, "symbol": "circle",
                        "line": {"color": "#92400e", "width": 1}},
            )
        )

    if grid.start is not None and robot_position is not None:
        figure.add_trace(
            go.Scatter(
                x=[grid.start[1]],
                y=[grid.start[0]],
                mode="markers",
                name="Start",
                marker={"color": "#0d9488", "size": 12, "symbol": "square-open",
                        "line": {"width": 2}},
            )
        )

    if robot_position is not None:
        figure.add_trace(
            go.Scatter(
                x=[robot_position[1]],
                y=[robot_position[0]],
                mode="markers+text",
                name="Robot",
                text=["R1"],
                textposition="middle center",
                textfont={"color": "white", "size": 9},
                marker={
                    "color": "#1d4ed8",
                    "size": 21,
                    "symbol": "square",
                    "line": {"color": "white", "width": 2},
                },
            )
        )

    figure.update_layout(
        height=max(500, min(850, grid.rows * 28)),
        margin={"l": 10, "r": 10, "t": 35, "b": 10},
        paper_bgcolor="#f7f9fc",
        plot_bgcolor="#dbe4ee",
        font={"color": "#24354b"},
        uirevision=f"map-{grid.rows}-{grid.columns}",
        dragmode="pan",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02},
        xaxis={
            "title": "Column",
            "dtick": max(1, grid.columns // 16),
            "showgrid": False,
            "zeroline": False,
            "range": [-0.5, grid.columns - 0.5],
            "constrain": "domain",
        },
        yaxis={
            "title": "Row",
            "dtick": max(1, grid.rows // 16),
            "showgrid": False,
            "zeroline": False,
            "range": [grid.rows - 0.5, -0.5],
            "scaleanchor": "x",
            "scaleratio": 1,
        },
    )
    return figure
