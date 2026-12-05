import webbrowser
import numpy as np
from pathlib import Path
import folium as fl
import plotly as pl
import plotly.graph_objects as go
import plotly.express as px
import jinja2 as ji
import pandas as pd
from main import FlightSummary, GraphData
import tkinter as tk
from tkinter import filedialog
import pyulog as pu

output_path = Path(__file__).resolve().parent / "output"


def get_file_path():
    root = tk.Tk()
    path = filedialog.askopenfilename(
        title="choose the ulog file",
        filetypes=[("ULG files", "*.ulg")],
    )
    if path:
        return path

def create_html_rapport(log, output_path):
    rapport_path = output_path / "output.html"
    templates_path = Path(__file__).resolve().parent / "templates"
    summary = FlightSummary.get_data(log)
    env = ji.Environment(
        loader=ji.FileSystemLoader(templates_path),
        autoescape=ji.select_autoescape(),
    )

    template = env.get_template("template.html")
    html_content = template.render(summary=summary)
    rapport_path.write_text(html_content, encoding="utf-8")
    webbrowser.open(rapport_path.as_uri())

def create_flight_graph(log, output_path):
    graph_path = output_path / "flight_graph.html"
    graph_data = GraphData()
    graph_data.get_xyz(log, "vehicle_global_position", "lat", "lon")
    coords = np.column_stack((graph_data.x, graph_data.y))
    scale_margin = "<style> .leaflet-control-scale {margin-bottom: 45px !important; } </style>"
    f_map = fl.Map(location = np.mean(coords, axis=0),
                   max_zoom = 19,
                   zoom_start = 18,
                   tiles="Esri.WorldImagery",
                   control_scale=True,
                   )
    fl.PolyLine(
        locations = coords,
        color="red",
        weight=5,
        tooltip="Flight path",
    ).add_to(f_map)
    f_map.get_root().header.add_child(fl.Element(scale_margin))

    f_map.fit_bounds(f_map.get_bounds())
    f_map.save(graph_path)


# def create_simple_graph(log, output_path):
#     graph_path = output_path / "simple_graph.html"
#     graph_data = GraphData
#     graph_data.get_graph_data(log)
#     x = graph_data["x"]
#     y = log.get_dataset("vehicle_local_position").data["y"]
#     z = log.get_dataset("vehicle_local_position").data["z"]
#     fig = go.Figure(go.Scatter(
#         x=y,
#         y=x,
#         mode="lines+markers",
#         marker=dict(size=5,
#                     color=-z,
#                     colorscale=["#05fa77", "#fa0509"],
#                     showscale=True,
#                     colorbar=dict(title="-z value")
#                     ),
#         line=dict(width=5,
#                   color="white",
#                   ),
#     ))
#     fig.write_html(graph_path)
#
log = pu.ULog(get_file_path())



def create_plotly_trace(log, x_field, y_field, z_field=None, dataset=None, colour_range=None, x_diff=False, y_diff=False):
    if dataset is not None:
        graph_data = GraphData()
        graph_data.get_xyz(log, dataset, x_field, y_field, z_field, colour_range)
        x = graph_data.x
        y = graph_data.y
        z = graph_data.z
    else:
        x=x_field
        y=y_field
        z=z_field
    if z_field is not None:
        if colour_range is None:
            colour_range = "Cividis"
    if diff_array is True: #changes arrays to differences of values
        x = np.diff(x)
        y = np.diff(y)
    trace = go.Scatter(
        x=x,
        y=y,
    mode="lines+markers",
    marker=dict(
        size=5,
        color=z,
        colorscale=colour_range,
        reversescale=True,
        showscale=(z is not None),
        colorbar=dict(title="z value") if z is not None else None
    ),
    line=dict(width=5,
              color="white" if z is not None else "red",
              ),
    )
    return trace

def create_plotly_graph(graph_name:str, trace_dict, ):
    graph_path = output_path / f"{graph_name}_graph.html"
    fig = go.Figure()
    counter = 0
    for trace_name, trace in trace_dict.items():
        trace.line.color = px.colors.qualitative.Safe[counter]
        trace.name = trace_name
        if counter > 0:
            trace.marker.showscale = False
        fig.add_trace(trace)
        counter += 1
    fig.update_layout(
        showlegend=True,
        legend=dict(x=0.01, y=0.99, bgcolor="white"),
    )
    fig.write_html(graph_path)


def convert_gps_to_coords(log):
    vehicle_global_position = log.get_dataset("vehicle_gps_position").data
    lat = vehicle_global_position["latitude_deg"]
    lon = vehicle_global_position["longitude_deg"]
    alt = vehicle_global_position["altitude_msl_m"]

    vehicle_local_position = log.get_dataset("vehicle_local_position").data
    ref_lat = vehicle_local_position["ref_lat"]
    ref_lon = vehicle_local_position["ref_lon"]
    ref_alt = vehicle_local_position["ref_alt"]

    gps_x = (lat - ref_lat[0]) * 111194.9266
    gps_y = (lon - ref_lon[0]) * 111319.49 * np.cos(np.deg2rad(ref_lat[0]))
    gps_z = -(alt - ref_alt[0])
    return gps_y, gps_x, gps_z




create_plotly_graph(
    "position",
    {
        "estimated": create_plotly_trace(log, "y", "x", "z", "vehicle_local_position"),
        "gps": create_plotly_trace(log, *convert_gps_to_coords(log)),
    }
)

create_plotly_graph(
    "Altitude_estimate",
    {
        "gps_altitude": create_plotly_trace(log, "timestamp", "altitude_msl_m", dataset="vehicle_gps_position"),
        "barometer_altitude": create_plotly_trace(log, "timestamp", "baro_alt_meter", dataset="vehicle_air_data"),
    }
)

create_plotly_graph(
    "Altitude_difference_estimate",
    {
        "gps_altitude_difference": create_plotly_trace(log, "timestamp", "altitude_msl_m", dataset="vehicle_gps_position", diff_array=True),
        "barometer_altitude_difference": create_plotly_trace(log, "timestamp", "baro_alt_meter", dataset="vehicle_air_data", diff_array=True),
    }
)

create_flight_graph(log, output_path)
create_html_rapport(log, output_path)
