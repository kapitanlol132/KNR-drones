import pyulog as pu
import pandas as pd
from pyulog.px4 import PX4ULog
from dataclasses import dataclass
file_directory = input("Proszę podać ścieżkę pliku: ")
if file_directory == "n":
    file_directory = r"C:\Users\Asus\Downloads\test_strona.ulg"
log = pu.ULog(file_directory)
print(log.data_list)
print(log.msg_info_dict)
print(log.start_timestamp)

@dataclass()
class FlightSummary:
    airframe: str
    hardware: str
    soft_ver: str
    os_ver: str
    estimator: str
    log_start_us: int #needs confirming
    log_dur_us: int
    veh_life_us: int
    veh_UUID: str
    flight_time_s: float | None = None
    distance: float|None = None
    max_altitude_dif: float|None = None
    average_speed: float|None = None
    max_speed: float|None = None
    hor_max_speed: float|None = None
    up_max_speed: float|None = None
    down_max_speed: float|None = None
    max_tilt_angle: float|None = None
    @classmethod
    def get_static_data(cls, log):
        px4_log = PX4ULog(log)
        hardware = log.msg_info_dict.get("ver_hw", "Unknown")
        veh_UUID = log.msg_info_dict.get("sys_uuid", "Unknown")
        soft_ver = log.get_version_info_str()
        #os_ver = (log.msg_info_dict.get("sys_os_name", "Unknown"), log.get_version_info_str())
        #os_ver_release doesn't seem to exist anywhere
        estimator = px4_log.get_estimator()
        hi = log.initial_parameters.get("LND_FLIGHT_T_HI", 0)
        lo = log.initial_parameters.get("LND_FLIGHT_T_LO", 0)
        veh_life_us = (hi << 32) | (lo & 0xFFFFFFFF)
        return hardware, veh_UUID, soft_ver, estimator, veh_life_us
    @classmethod
    def decode_hex_version(cls, version):
        if version != "Unknown":
            version = version.replace("0x", "", 1)
            major = version[:2]
            minor = version[2:4]
            patch = version[4:6]
            v_type = version[6:]
            return major, minor, path, v_type
        else:
            return "Unknown"
result = FlightSummary.get_static_data(log)
print("Static data: ", result)












