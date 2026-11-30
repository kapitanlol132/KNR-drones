import webbrowser
import numpy as np
from pathlib import Path
import folium as fl
import plotly as pl
import plotly.graph_objects as go
import plotly.express as px
import jinja2 as ji
import pandas as pd
from main import FlightSummary, log, GraphData

def create_html_rapport(log):
    global output_path
    summary = FlightSummary.get_data(log)
    env = ji.Environment(
        loader=ji.FileSystemLoader("templates"),
        autoescape=ji.select_autoescape(),
    )

    template = env.get_template("template.html")
    html_content = template.render(summary=summary)
    output_path.write_text(html_content, encoding="utf-8")
    webbrowser.open(output_path.as_uri())

output_path = Path(__file__).resolve().parent / "output" / "output.html"

def create_flight_graph():
    graph_path = Path(__file__).resolve().parent / "output" / "flight_graph.html"
    graph_data = GraphData()
    graph_data.get_graph_data(log)
    coords = graph_data.lat_lon_matrix
    f_map = fl.Map(location = np.mean(coords, axis=0),
                   zoom_start = 19,
                   tiles="Esri.WorldImagery",
                   control_scale=True,
                   )
    fl.PolyLine(
        locations = coords,
        color="red",
        weight=5,
        tooltip="Flight path",
    ).add_to(f_map)

    f_map.fit_bounds(f_map.get_bounds())
    f_map.save(graph_path)


create_flight_graph()
create_html_rapport(log)

