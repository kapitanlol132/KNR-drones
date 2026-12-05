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




def get_file_path():
    root = tk.Tk()
    path = filedialog.askopenfilename(
        title="choose the ulog file",
        filetypes=[("ULG files", "*.ulg")],
    )
    if path:
        return path


output_path = Path(__file__).resolve().parent / "output"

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
    graph_data.get_graph_data(log)
    coords = graph_data.lat_lon_matrix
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


def create_simple_graph(log, output_path):
    graph_path = output_path / "simple_graph.html"
    x = log.get_dataset("vehicle_local_position").data["x"]
    y = log.get_dataset("vehicle_local_position").data["y"]
    z = log.get_dataset("vehicle_local_position").data["z"]
    fig = go.Figure(go.Scatter(
        x=y,
        y=x,
        mode="lines+markers",
        marker=dict(size=5,
                    color=-z,
                    colorscale=["#05fa77", "#fa0509"],
                    showscale=True,
                    colorbar=dict(title="-z value")
                    ),
        line=dict(width=5,
                  color="white",
                  ),
    ))
    fig.write_html(graph_path)

log = pu.ULog(get_file_path())
create_flight_graph(log, output_path)
create_simple_graph(log, output_path)
create_html_rapport(log, output_path)
