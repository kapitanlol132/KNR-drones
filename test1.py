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



print(log.get_dataset("vehicle_local_position").data)

import pandas as pd
from hampel import hampel

# Sample data as a pandas.Series
data = pd.Series([1.0, 2.0, 3.0, 100.0, 4.0, 5.0, 6.0])

# Apply the Hampel filter
result = hampel(data, window_size=3, n_sigma=3.0)

print(result.filtered_data)


def get_max_tilt_angle(log, px4_log):
    try:
        px4_log.add_roll_pitch_yaw()
        vehicle_altitude = log.get_dataset("vehicle_attitude").data
        roll_rad = vehicle_altitude["roll"]
        pitch_rad = vehicle_altitude["pitch"]
    except (ValueError, IndexError, KeyError):
        return None
    cos_roll = np.cos(roll_rad)
    cos_pitch = np.cos(pitch_rad)
    tilt_array = np.arccos(cos_roll * cos_pitch)
    max_tilt_angle = np.rad2deg(np.max(tilt_array))
    return max_tilt_angle

print(get_max_tilt_angle(log, px4_log))