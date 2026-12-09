import webbrowser
import numpy as np
from pathlib import Path
import folium as fl
import plotly as pl
import plotly.graph_objects as go
import plotly.express as px
import jinja2 as ji
from main import FlightSummary
import tkinter as tk
from tkinter import filedialog
from tkinterdnd2 import TkinterDnD, DND_FILES
import pyulog as pu
from pyulog.px4 import PX4ULog
from tsdownsample import MinMaxLTTBDownsampler
from database import save_flight, get_file_hash
import traceback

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

    def create_plotly_trace(self, markers=False):
        trace = go.Scatter(
            x=self.x,
            y=self.y,
            mode="lines+markers" if markers is True else "lines",
            marker=dict(
                size=3,
                color=self.z,
                colorscale=self.colour_range,
                reversescale=True,
                showscale=(self.z is not None),
                colorbar=dict(title="z value") if self.z is not None else None
            ) if markers is True else None,
            line=dict(width=2,
                      color="white" if self.z is not None else "red",
                      ),
        )
        return trace

    def downsample(self, n_out=3000):
        if len(self.x) <= n_out:
            return self
        x = np.ascontiguousarray(self.x)
        y = np.ascontiguousarray(self.y)
        index = MinMaxLTTBDownsampler().downsample(x, y, n_out=n_out)
        self.x = x[index]
        self.y = y[index]
        if self.z is not None:
            self.z = self.z[index]
        return self

def create_html_rapport(summary, output_path, error_list):
    rapport_path = output_path / "output.html"
    templates_path = Path(__file__).resolve().parent / "templates"
    env = ji.Environment(
        loader=ji.FileSystemLoader(templates_path),
        autoescape=ji.select_autoescape(),
    )

    template = env.get_template("template.html")
    html_content = template.render(summary=summary, error_list = error_list)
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


def create_plotly_graph(graph_name:str, trace_dict, output_path):
    graph_path = output_path / f"{graph_name}_graph.html"
    fig = go.Figure()
    counter = 0
    for trace_name, trace in trace_dict.items():
        trace.line.color = px.colors.qualitative.Bold[counter % len(px.colors.qualitative.Bold)]
        trace.name = trace_name
        if counter > 0:
            trace.marker.showscale = False
        fig.add_trace(trace)
        counter += 1
    fig.update_layout(
        showlegend=True,
        legend=dict(x=0.01, y=0.99, bgcolor="white"),
    )
    fig.write_html(graph_path, include_plotlyjs="directory")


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

def position_graph(log, output_path):
    traces ={
            "estimated": GraphData.from_dataset(log, "vehicle_local_position", "y", "x", "z").create_plotly_trace(False),
            "gps": GraphData.from_array(*convert_gps_to_coords(log)).create_plotly_trace(False)
        }
    create_plotly_graph("position",traces, output_path)

def altitude_est_graph(log, output_path):
    traces = {
            "gps_altitude": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "altitude_msl_m").downsample().create_plotly_trace(False),
            "barometer_altitude": GraphData.from_dataset(log, "vehicle_air_data", "timestamp", "baro_alt_meter").downsample().create_plotly_trace(False),}

    create_plotly_graph("altitude_estimate",traces, output_path)

def alt_diff_est_graph(log, output_path):
    gps_alt_diff = GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "altitude_msl_m")
    gps_alt_diff.y = gps_alt_diff.y - gps_alt_diff.y[0]
    gps_alt_diff.x = gps_alt_diff.x
    bar_alt_diff = GraphData.from_dataset(log, "vehicle_air_data", "timestamp", "baro_alt_meter")
    bar_alt_diff.y = bar_alt_diff.y - bar_alt_diff.y[0]
    bar_alt_diff.x = bar_alt_diff.x
    create_plotly_graph(
        "altitude_difference_estimate",
        {
            "gps_altitude_difference": gps_alt_diff.downsample().create_plotly_trace(),
            "barometer_altitude_difference": bar_alt_diff.downsample().create_plotly_trace(),
        },
        output_path,
    )

def angle_graph(log, px4_log, output_path, angle:str):
    px4_log.add_roll_pitch_yaw()
    ang_est = GraphData.from_dataset(log, "vehicle_attitude", "timestamp", angle)
    ang_est.y = np.rad2deg(ang_est.y)
    ang_est.downsample()
    ang_sp = GraphData.from_dataset(log, "vehicle_attitude_setpoint", "timestamp", f"{angle}_d")
    ang_sp.y = np.rad2deg(ang_sp.y)
    ang_sp.downsample()
    create_plotly_graph(
        angle,
        {
            f"{angle}_estimated": ang_est.create_plotly_trace(),
            f"{angle}_setpoint": ang_sp.create_plotly_trace(),
        },
        output_path,
    )

def angle_rate_graph(log, output_path, angle:str):
    axis = {"roll": 0, "pitch": 1, "yaw": 2}[angle]
    rate_est = GraphData.from_dataset(log, "vehicle_angular_velocity", "timestamp", f"xyz[{axis}]")
    rate_est.y = np.rad2deg(rate_est.y)
    rate_est.downsample()
    rate_sp = GraphData.from_dataset(log, "vehicle_rates_setpoint", "timestamp", angle)
    rate_sp.y = np.rad2deg(rate_sp.y)
    rate_sp.downsample()
    create_plotly_graph(
        f"{angle}_rate",
        {
            f"{angle}_rate_estimated": rate_est.create_plotly_trace(),
            f"{angle}_rate_setpoint": rate_sp.create_plotly_trace(),
        },
        output_path,
    )

def locations_graph(log, output_path, location:str = "x"):
    trace_x ={"x": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "x").downsample().create_plotly_trace(),}
    trace_y = {"y": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "y").downsample().create_plotly_trace(),}
    trace_z = {"z": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "z").downsample().create_plotly_trace(),}

    create_plotly_graph("local_x_position", trace_x ,output_path)
    create_plotly_graph("local_y_position",trace_y, output_path)
    create_plotly_graph("local_z_position", trace_z, output_path)

def velocity_graph(log, output_path):
    traces = {
        "x_velocity": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "vx").downsample().create_plotly_trace(),
        "y_velocity": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "vy").downsample().create_plotly_trace(),
        "z_velocity": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "vz").downsample().create_plotly_trace(),}

    create_plotly_graph("velocity", traces, output_path)

def power_graph(log, output_path):
    traces = {
        "battery_voltage": GraphData.from_dataset(log, "battery_status", "timestamp", "voltage_v").create_plotly_trace(),
        "battery_current": GraphData.from_dataset(log, "battery_status", "timestamp", "current_a").create_plotly_trace(),
        "battery_remaining": GraphData.from_dataset(log, "battery_status", "timestamp", "remaining").create_plotly_trace(),
        "ocv_estimate": GraphData.from_dataset(log, "battery_status", "timestamp", "ocv_estimate_filtered").create_plotly_trace(),}

    create_plotly_graph("power",traces ,output_path)

def discharged_amount_graph(log, output_path):
    trace = {
        "discharged_amount": GraphData.from_dataset(log, "battery_status", "timestamp", "discharged_mah").create_plotly_trace(),
    }
    create_plotly_graph("discharge", trace, output_path)



def manual_control_graph(log, output_path):
    traces = {
        "roll_Y": GraphData.from_dataset(log, "manual_control_setpoint", "timestamp", "roll").downsample().create_plotly_trace(),
        "pitch_X": GraphData.from_dataset(log, "manual_control_setpoint", "timestamp", "pitch").downsample().create_plotly_trace(),
        "yaw": GraphData.from_dataset(log, "manual_control_setpoint", "timestamp", "yaw").downsample().create_plotly_trace(),
        "throttle": GraphData.from_dataset(log, "manual_control_setpoint", "timestamp", "throttle").downsample().create_plotly_trace(),
        "aux1": GraphData.from_dataset(log, "manual_control_setpoint", "timestamp", "aux1").downsample().create_plotly_trace(),
        "aux2": GraphData.from_dataset(log, "manual_control_setpoint", "timestamp", "aux2").downsample().create_plotly_trace(),
        "kill_switch": GraphData.from_dataset(log, "manual_control_switches", "timestamp", "kill_switch").downsample().create_plotly_trace(),
    }
    create_plotly_graph("manual_control", traces, output_path)

def flight_mode(log, output_path):
    trace = {
        "flight_mode": GraphData.from_dataset(log, "vehicle_status", "timestamp", "nav_state").downsample().create_plotly_trace(),
    }
    create_plotly_graph("flight_mode", trace, output_path)


def actuator_graph(log, output_path):
    motor_count = {"Quadrotor": 4, "Hexarotor": 6, "Octorotor": 8, "Tricopter": 3}.get(PX4ULog(log).get_mav_type(), 4)
    traces = {
        "roll": GraphData.from_dataset(log, "vehicle_torque_setpoint", "timestamp", "xyz[0]").downsample().create_plotly_trace(),
        "pitch": GraphData.from_dataset(log, "vehicle_torque_setpoint", "timestamp", "xyz[1]").downsample().create_plotly_trace(),
        "yaw": GraphData.from_dataset(log, "vehicle_torque_setpoint", "timestamp", "xyz[2]").downsample().create_plotly_trace(),
        "thrust_down": GraphData.from_dataset(log, "vehicle_thrust_setpoint", "timestamp", "xyz[2]").downsample().create_plotly_trace(),
        "thrust_forward": GraphData.from_dataset(log, "vehicle_thrust_setpoint", "timestamp", "xyz[0]").downsample().create_plotly_trace()
    }
    for i in range(motor_count):
        traces[f"motor_{i + 1}"] = GraphData.from_dataset(log, "actuator_motors", "timestamp", f"control[{i}]").downsample().create_plotly_trace()

    create_plotly_graph("actuators", traces, output_path)

def accel_graph(log, output_path):
    traces = {
        "accel_x": GraphData.from_dataset(log, "sensor_combined", "timestamp", "accelerometer_m_s2[0]").downsample().create_plotly_trace(),
        "accel_y": GraphData.from_dataset(log, "sensor_combined", "timestamp", "accelerometer_m_s2[1]").downsample().create_plotly_trace(),
        "accel_z": GraphData.from_dataset(log, "sensor_combined", "timestamp", "accelerometer_m_s2[2]").downsample().create_plotly_trace(),
    }
    create_plotly_graph("raw_acceleration", traces, output_path)


def gyro_graph(log, output_path):
    traces = {
        "gyro_x": GraphData.from_dataset(log, "sensor_combined", "timestamp", "gyro_rad[0]").downsample().create_plotly_trace(),
        "gyro_y": GraphData.from_dataset(log, "sensor_combined", "timestamp", "gyro_rad[1]").downsample().create_plotly_trace(),
        "gyro_z": GraphData.from_dataset(log, "sensor_combined", "timestamp", "gyro_rad[2]").downsample().create_plotly_trace(),
    }
    create_plotly_graph("raw_angular_speed", traces, output_path)


def magnetic_field_graph(log, output_path):
    traces = {
        "mag_x": GraphData.from_dataset(log, "vehicle_magnetometer", "timestamp", "magnetometer_ga[0]").downsample().create_plotly_trace(),
        "mag_y": GraphData.from_dataset(log, "vehicle_magnetometer", "timestamp", "magnetometer_ga[1]").downsample().create_plotly_trace(),
        "mag_z": GraphData.from_dataset(log, "vehicle_magnetometer", "timestamp", "magnetometer_ga[2]").downsample().create_plotly_trace(),
    }
    create_plotly_graph("raw_magnetic_field", traces, output_path)


def bottom_distance_graph(log, output_path):
    traces = {
        "dist_bottom": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "dist_bottom").downsample().create_plotly_trace(),
        "dist_bottom_valid": GraphData.from_dataset(log, "vehicle_local_position", "timestamp", "dist_bottom_valid").create_plotly_trace(),
    }
    create_plotly_graph("bottom_distance", traces, output_path)

def uncertainty_graph(log, output_path):
    traces = {
        "horizontal_position_uncertainty": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "eph").create_plotly_trace(),
        "vertical_position_uncertainty": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "epv").create_plotly_trace(),
        "speed_accuracy": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "s_variance_m_s").create_plotly_trace(),
        "heading_accuracy": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "c_variance_rad").create_plotly_trace(),
    }
    create_plotly_graph("accuracy", traces, output_path)

def satellites_used(log, output_path):
    trace = {
        "satellites_used": GraphData.from_dataset(log, "vehicle_gps_position", "timestamp", "satellites_used").create_plotly_trace(),
    }
    create_plotly_graph("satellites_used", trace, output_path)

def cpu_ram_load(log, output_path):
    cpu_load = GraphData.from_dataset(log, "cpuload", "timestamp", "load")
    cpu_load.y = cpu_load.y * 100
    ram_usage = GraphData.from_dataset(log, "cpuload", "timestamp", "ram_usage")
    ram_usage.y = ram_usage.y * 100
    traces = {
        "cpu_load %": cpu_load.create_plotly_trace(),
        "ram_usage %": ram_usage.create_plotly_trace(),
    }
    create_plotly_graph("cpu_ram_load", traces, output_path)


def try_to(error_list, function, *args):
    try:
        function(*args)
    except Exception:
        error_str = traceback.format_exc()
        error_list.append((function.__name__, error_str))




def run_rapport(path):
    error_list = []
    file_hash = get_file_hash(path)
    output_path = Path(__file__).resolve().parent / "output" / f"{Path(path).stem}_{file_hash[:8]}"
    output_path.mkdir(parents=True, exist_ok=True)
    log = pu.ULog(path)
    px4_log = PX4ULog(log)
    summary = FlightSummary.get_data(log)
    try_to(error_list, alt_diff_est_graph, log, output_path)
    try_to(error_list, create_flight_graph, log, output_path)
    try_to(error_list, angle_graph, log, px4_log, output_path, "roll")
    try_to(error_list, angle_graph, log, px4_log, output_path, "pitch")
    try_to(error_list, angle_graph, log, px4_log, output_path, "yaw")
    try_to(error_list, angle_rate_graph, log, output_path, "roll")
    try_to(error_list, angle_rate_graph, log, output_path, "pitch")
    try_to(error_list, angle_rate_graph, log, output_path, "yaw")
    try_to(error_list, actuator_graph, log, output_path)
    try_to(error_list,manual_control_graph, log, output_path)
    try_to(error_list, accel_graph, log, output_path)
    try_to(error_list, gyro_graph, log, output_path)
    try_to(error_list, magnetic_field_graph, log, output_path)
    try_to(error_list, bottom_distance_graph, log, output_path)
    try_to(error_list, uncertainty_graph, log, output_path)
    try_to(error_list, discharged_amount_graph, log, output_path)
    try_to(error_list, flight_mode, log, output_path)
    try_to(error_list, satellites_used, log, output_path)
    try_to(error_list, altitude_est_graph, log, output_path)
    try_to(error_list, position_graph, log, output_path)
    try_to(error_list, locations_graph, log, output_path)
    try_to(error_list, power_graph, log, output_path)
    try_to(error_list, velocity_graph, log, output_path)
    try_to(error_list, cpu_ram_load, log, output_path)
    create_html_rapport(summary, output_path, error_list)
    save_flight(summary, path, file_hash, output_path)

def start_rapport():
    root = TkinterDnD.Tk()
    root.title("ULog report")
    root.geometry("1000x500")
    drop_zone = tk.Label(root, text="Drop .ulg file here\nor click to choose", relief="groove")
    drop_zone.pack(fill="both", expand=True, padx=20, pady=20)

    def on_drop(event):
        path = root.tk.splitlist(event.data)[0]
        run_rapport(path)

    def on_click(event):
        path = filedialog.askopenfilename(
            title="choose the ulog file",
            filetypes=[("ULG files", "*.ulg")],
        )
        if path:
            run_rapport(path)

    drop_zone.drop_target_register(DND_FILES)
    drop_zone.dnd_bind("<<Drop>>", on_drop)
    drop_zone.bind("<Button-1>", on_click)
    root.mainloop()

if __name__ == "__main__":
    start_rapport()
