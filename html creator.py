import webbrowser
import numpy as np
from pathlib import Path
import folium as fl
import plotly as pl
import plotly.graph_objects as go
import plotly.express as px
import jinja2 as ji
import pandas as pd
from main import FlightSummary
import tkinter as tk
from tkinter import filedialog
import pyulog as pu

output_path = Path(__file__).resolve().parent / "output"


class GraphData:
    def __init__(self, x, y, z, colour_range, colour_meaning):
        self.x = x
        self.y = y
        self.z = z #array of values setting the colour from colour_range
        self.colour_range = colour_range #a named colour scale
        self.colour_meaning = colour_meaning

    @classmethod
    def from_dataset(cls, log, dataset, hor_field, ver_field, colour_field=None, colour_range=None):
        data = log.get_dataset(dataset).data
        x = data[hor_field]
        y = data[ver_field]
        colour_meaning = colour_field
        if colour_field is not None:
            z = data[colour_field]
            if colour_range is None:
                colour_range = "Cividis"
        else:
            z = None
        if hor_field == "timestamp":
            x = x.astype(np.int64)
            start_time = log.start_timestamp
            x = x - start_time
            x = x / 1000000
        return cls(
            x=x,
            y=y,
            z=z,
            colour_range=colour_range,
            colour_meaning=colour_meaning,
        )

    @classmethod
    def from_array(cls, hor_array, ver_array, colour_values=None, colour_range=None, colour_label=None):
        x = hor_array
        y = ver_array
        z = colour_values
        if colour_values is not None:
            colour_meaning = colour_label
            if colour_range is None:
                colour_range = "Cividis"
        else:
            colour_meaning = None
        return cls(
            x=x,
            y=y,
            z=z,
            colour_range=colour_range,
            colour_meaning=colour_meaning,
        )

    def create_plotly_trace(self):
        trace = go.Scatter(
            x=self.x,
            y=self.y,
            mode="lines+markers",
            marker=dict(
                size=5,
                color=self.z,
                colorscale=self.colour_range,
                reversescale=True,
                showscale=(self.z is not None),
                colorbar=dict(title="z value") if self.z is not None else None
            ),
            line=dict(width=5,
                      color="white" if self.z is not None else "red",
                      ),
        )
        return trace


def get_file_path():
    root = tk.Tk()
    root.withdraw()
    while True:
        path = filedialog.askopenfilename(
            title="choose the ulog file",
            filetypes=[("ULG files", "*.ulg")],
        )
        if path:
            return path

log = pu.ULog(get_file_path())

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
    graph_data = GraphData.from_dataset(log, "vehicle_global_position", "lat", "lon")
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
        "estimated": GraphData.from_dataset(log, "vehicle_local_position", "y", "x", "z").create_plotly_trace(),
        "gps": GraphData.from_array(*convert_gps_to_coords(log)).create_plotly_trace()
    }
)

create_plotly_graph(
    "altitude_estimate",
    {
        "gps_altitude": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "altitude_msl_m").create_plotly_trace(),
        "barometer_altitude": GraphData.from_dataset(log, "vehicle_air_data", "timestamp", "baro_alt_meter").create_plotly_trace()
    }
)

def alt_diff_est_graph(log):
    gps_alt_diff = GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "altitude_msl_m")
    gps_alt_diff.y = gps_alt_diff.y - gps_alt_diff.y[0]
    gps_alt_diff.x = gps_alt_diff.x
    bar_alt_diff = GraphData.from_dataset(log, "vehicle_air_data", "timestamp", "baro_alt_meter")
    bar_alt_diff.y = bar_alt_diff.y - bar_alt_diff.y[0]
    bar_alt_diff.x = bar_alt_diff.x
    create_plotly_graph(
        "altitude_difference_estimate",
        {
            "gps_altitude_difference": gps_alt_diff.create_plotly_trace(),
            "barometer_altitude_difference": bar_alt_diff.create_plotly_trace(),
        }
    )



alt_diff_est_graph(log)
create_flight_graph(log, output_path)
create_html_rapport(log, output_path)
