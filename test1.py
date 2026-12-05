import pyulog as pu
from pyulog.px4 import PX4ULog
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
log = pu.ULog(r"C:\Users\Asus\Downloads\test_strona.ulg")
px4_log = PX4ULog(log)
data_array = log.data_list

print("Lista danych:", data_array)

print(f"W liście jest {len(data_array)} rzeczy")
counter = 0
for i in data_array:
    print(i.name)
    print(i.multi_id)
    if i.name == "vehicle_local_position":
        print(counter)
        break
    counter += 1
t1 = data_array[104]
print(data_array[104].name)
print(type(t1.data))
print(t1.data.keys())
print(t1.data['timestamp'])

#print(log.get_dataset("estimator_states").data)

print(log.initial_parameters.get("SYS_AUTOSTART"))
print(log.initial_parameters.get("LND_FLIGHT_T_HI"))
print(log.initial_parameters.get("LND_FLIGHT_T_LO"))
print(log.get_version_info_str())
print(log.msg_info_dict.get("ver_os_release", "no such shit"))
print(log.msg_info_dict)

mav_type = PX4ULog(log).get_mav_type()
print(mav_type)


def get_log_start(log):
    time_zone = ZoneInfo("Europe/Warsaw")
    boot_time_us = log.msg_info_dict.get("boot_time_utc_us", "Unknown")
    if boot_time_us != "Unknown":
        log_start = datetime.fromtimestamp(boot_time_us / 1000000, time_zone)
    else:
        return "Unknown"
    return log_start


for i in range(len(data_array)):
    print(data_array[i].name)


import pandas as pd
from hampel import hampel
import plotly as pl
import plotly.graph_objects as go


def test_map(log):
    x = log.get_dataset("vehicle_local_position").data["x"]
    y = log.get_dataset("vehicle_local_position").data["y"]
    z = log.get_dataset("vehicle_local_position").data["z"]
    fig = go.Figure(go.Scatter(
        x=x,
        y=y,
        mode="lines+markers",
        marker=dict(size=5,
                    color=-z,
                    colorscale=["#05fa77", "#fa0509"],
                    showscale=True,
                    colorbar=dict(title="z value")
                    ),
        line=dict(width=5,
                  color="white",
                  ),
    ))
    fig.show(renderer="browser")


lat = log.get_dataset("vehicle_gps_position").data["latitude_deg"]
lon = log.get_dataset("vehicle_gps_position").data["longitude_deg"]
alt = log.get_dataset("vehicle_gps_position").data["altitude_msl_m"]

ref_lat = log.get_dataset("vehicle_local_position").data["ref_lat"]
ref_lon = log.get_dataset("vehicle_local_position").data["ref_lon"]
ref_alt = log.get_dataset("vehicle_local_position").data["ref_alt"]

gps_x = (lat - ref_lat[0]) * 111194.9266
gps_y = (lon - ref_lon[0]) * 111194.9266 * (ref_lat[0] * 0.01745329252)
gps_z = -(alt - ref_alt[0])
print(log.get_dataset("vehicle_air_data").data["baro_alt_meter"])

