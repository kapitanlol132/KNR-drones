import pyulog as pu
from pyulog.px4 import PX4ULog
from dataclasses import dataclass, asdict
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
from enum import Enum, auto
import webbrowser
from pathlib import Path





class SpeedVariants(Enum):
    ALL = auto() #3D speed (horizontal + vertical)
    HORIZONTAL = auto() #horizontal speed
    UP = auto() #vertical up speed
    DOWN = auto() #vertical down speed


@dataclass()
class VelocityData:
    x_velocity: np.ndarray
    y_velocity: np.ndarray
    z_velocity: np.ndarray
    xyz_validation_mask: np.ndarray
    xy_validation_mask: np.ndarray
    z_validation_mask: np.ndarray
    timestamp: np.ndarray
    @classmethod
    def get_speed_and_validation(cls, log):
        try:
            vehicle_local_position = log.get_dataset("vehicle_local_position").data
            x_velocity = np.array(vehicle_local_position["vx"])
            y_velocity = np.array(vehicle_local_position["vy"])
            z_velocity = np.array(vehicle_local_position["vz"])
            xy_valid = np.array(vehicle_local_position["v_xy_valid"])
            z_valid = np.array(vehicle_local_position["v_z_valid"])
            xyz_validation_mask = (xy_valid & z_valid).astype(bool)
            xy_validation_mask = xy_valid.astype(bool)
            z_validation_mask = z_valid.astype(bool)
            timestamp = np.array(vehicle_local_position["timestamp"])
        except (KeyError, IndexError):
            return None
        return cls(
            x_velocity=x_velocity,
            y_velocity=y_velocity,
            z_velocity=z_velocity,
            xyz_validation_mask=xyz_validation_mask,
            xy_validation_mask=xy_validation_mask,
            z_validation_mask=z_validation_mask,
            timestamp=timestamp,
        )




@dataclass()
class FlightSummary:
    airframe: str
    hardware: str
    soft_ver: str
    os_ver: str
    estimator: str
    log_start: datetime | str
    veh_life: int
    veh_UUID: str
    log_dur: str | None = None
    flight_time_s: float | None = None
    hor_distance: float|None = None
    max_altitude_diff: float|None = None
    all_average_speed: float|None = None
    all_max_speed: float|None = None
    hor_max_speed: float|None = None
    up_max_speed: float|None = None
    down_max_speed: float|None = None
    max_tilt_angle: float|None = None
    @classmethod
    def get_data(cls, log):
        px4_log = PX4ULog(log)
        velocity_data = VelocityData.get_speed_and_validation(log)
        hardware = log.msg_info_dict.get("ver_hw", "Unknown")
        veh_UUID = log.msg_info_dict.get("sys_uuid", "Unknown")
        soft_ver = log.get_version_info_str()
        os_ver = cls.decode_hex_version((log.msg_info_dict.get("sys_os_ver_release", "Unknown")))
        estimator = px4_log.get_estimator()
        airframe = cls.get_airframe(log)
        log_start = cls.get_log_start(log)
        log_dur = cls.get_log_dur(log)
        veh_life = cls.get_vehicle_life(log)
        hor_distance = cls.get_hor_distance(log)
        flight_time_s = cls.get_flight_time(log)
        all_average_speed = cls.get_average_speed(velocity_data)
        all_max_speed = cls.get_max_speed(velocity_data)
        hor_max_speed = cls.get_max_speed(velocity_data, SpeedVariants.HORIZONTAL)
        up_max_speed = cls.get_max_speed(velocity_data, SpeedVariants.UP)
        down_max_speed = cls.get_max_speed(velocity_data, SpeedVariants.DOWN)
        max_altitude_diff = cls.get_max_altitude_diff(log)
        max_tilt_angle = cls.get_max_tilt_angle(log, px4_log)
        return cls(
            hardware=hardware,
            veh_UUID=veh_UUID,
            soft_ver=soft_ver,
            estimator=estimator,
            veh_life=veh_life,
            os_ver=os_ver,
            airframe=airframe,
            log_start=log_start,
            log_dur=log_dur,
            hor_distance=hor_distance,
            all_average_speed=all_average_speed,
            flight_time_s=flight_time_s,
            all_max_speed=all_max_speed,
            hor_max_speed=hor_max_speed,
            up_max_speed=up_max_speed,
            down_max_speed=down_max_speed,
            max_altitude_diff=max_altitude_diff,
            max_tilt_angle=max_tilt_angle,

        )
    @staticmethod
    def decode_hex_version(os_ver):
        type_dict = {
            0: "dev",
            64: "alpha",
            128: "beta",
            192: "release candidate",
            255: "official release"
        }
        if os_ver != "Unknown":
            os_ver = hex(os_ver)
            os_ver = str(os_ver)
            os_ver = os_ver.replace("0x", "", 1)
            if len(os_ver) < 8:
                os_ver = "0" * (8-len(os_ver)) + os_ver
            major = int(os_ver[:2], 16)
            minor = int(os_ver[2:4], 16)
            patch = int(os_ver[4:6], 16)
            v_type = int(os_ver[6:], 16)
            v_type = type_dict.get(v_type, "Unknown")
            decoded_version = f"{major}.{minor}.{patch} ({v_type})"
            return decoded_version
        else:
            return "Unknown"


    @staticmethod
    def format_us_duration(duration_us):
        duration_s = duration_us / 1000000
        duration_s = np.round(duration_s, decimals = 3)
        if duration_s >= 60:
            min = int(duration_s // 60)
            sec = np.round(duration_s % 60, decimals = 3)
            duration = f"{min} minutes {sec} seconds"
            return duration
        duration = f"{duration_s} seconds"
        return duration

    @classmethod
    def get_vehicle_life(cls, log):
        hi = log.initial_parameters.get("LND_FLIGHT_T_HI", 0)
        lo = log.initial_parameters.get("LND_FLIGHT_T_LO", 0)
        veh_life_us = (hi << 32) | (lo & 0xFFFFFFFF)
        veh_life = cls.format_us_duration(veh_life_us)
        return veh_life


    @classmethod
    def get_airframe(cls, log):
        ID_dict = {
            4001: "Generic Quadrocopter",
            4014: "S500 Generic",
            4015: "Holybroo S500",
            4016: "PX4 Vision Dev Kit V1",
            4017: "NXP HoverGames",
            4019: "Holybro X500 V2",
            4020: "PX4 Vision Dev Kit v1.5",
            4041: "BetaFPV Beta75X 2S Brushless Whoop",
            4050: "Generic 250 Racer",
            4052: "HolyBro QAV250",
            4053: "Holybro Kopis 2",
            6001: "Generic Hexarotor x geometry",
            7001: "Generic Hexarotor + geometry",
            8001: "Generic Octocopter X geometry",
        }
        airframe_id = log.initial_parameters.get("SYS_AUTOSTART", "Unknown")
        mav_type = PX4ULog(log).get_mav_type()
        airframe_name = ID_dict.get(airframe_id, str(airframe_id))
        airframe = airframe_name + " " + mav_type
        return airframe
    @staticmethod
    def get_log_start(log):
        time_zone = ZoneInfo("Europe/Warsaw")
        boot_time_us = log.msg_info_dict.get("boot_time_utc_us", "Unknown")
        if boot_time_us != "Unknown":
            log_start = datetime.fromtimestamp(boot_time_us / 1000000, time_zone)
        else:
            log_start = "Unknown"
        log_start = log_start.replace(microsecond=0)
        return log_start
    @classmethod
    def get_log_dur(cls, log):
        log_start_us = log.start_timestamp
        log_end_us = log.last_timestamp
        log_dur_us = log_end_us - log_start_us
        log_dur = cls.format_us_duration(log_dur_us)
        return log_dur
    @staticmethod
    def get_hor_distance(log):
        try:
            veh_loc_pos = log.get_dataset("vehicle_local_position").data
            x_array = np.array(veh_loc_pos["x"])
            y_array = np.array(veh_loc_pos["y"])
            x_vector = np.diff(x_array)
            y_vector = np.diff(y_array)
            vector_matrix = np.column_stack((x_vector, y_vector))
            distance = np.sum(np.linalg.norm(vector_matrix, axis=1))
            return distance
        except (IndexError, KeyError):
            return None
    @classmethod
    def get_flight_time(cls, log):
        try:
            landed_array = np.array(log.get_dataset("vehicle_land_detected").data["landed"])
            timestamp_array = np.array(log.get_dataset("vehicle_land_detected").data["timestamp"])
        except (IndexError, KeyError):
            return None
        state_change_array = np.diff(landed_array)
        if np.all(landed_array == 1):  # if the drone never flies
            return 0
        time_change_array = np.diff(timestamp_array)
        state_change_index = np.nonzero(state_change_array)[0]
        if np.size(state_change_index) == 0:
            return None
        if (state_change_array[state_change_index[0]] == 1) or (
                state_change_array[state_change_index[-1]] == -1):  # if the drone starts flying or ends flying
            return None
        state_change_index += 1
        split_arrays = np.split(time_change_array, state_change_index)
        flight_array = np.concatenate(split_arrays[1::2])
        flight_time_us = np.sum(flight_array)
        flight_time = cls.format_us_duration(flight_time_us)
        return flight_time # unfinished edge cases single sample in air
    @staticmethod
    def get_average_speed(velocity_data):
        if velocity_data is None:
            return None
        x_velocity = velocity_data.x_velocity
        y_velocity = velocity_data.y_velocity
        z_velocity = velocity_data.z_velocity
        timestamp = velocity_data.timestamp
        xyz_validation_mask = velocity_data.xyz_validation_mask
        velocity_matrix = np.column_stack((x_velocity, y_velocity, z_velocity))
        if np.size(timestamp) < 2:
            average_velocity = np.round(np.linalg.norm(velocity_matrix, axis=1).item(), decimals = 3)
            return average_velocity  # only one sample
        interval_mask = xyz_validation_mask[:-1] & xyz_validation_mask[1:]
        time_vector = np.diff(timestamp)
        velocity_matrix = np.linalg.norm(velocity_matrix, axis=1)
        velocity_matrix_intervals = (velocity_matrix[:-1] + velocity_matrix[1:]) / 2
        velocity_matrix_intervals = velocity_matrix_intervals[interval_mask]  # safeguard against invalid samples
        time_vector = time_vector[interval_mask]
        if np.size(velocity_matrix_intervals) == 0:
            return None
        average_speed = np.round(np.average(velocity_matrix_intervals, axis=0, weights=time_vector), decimals = 3)
        return average_speed

    @staticmethod
    def get_max_speed(velocity_data: VelocityData, speed_variant: SpeedVariants = SpeedVariants.ALL):
        if velocity_data is None:
            return None
        match speed_variant:
            case SpeedVariants.ALL:
                xyz_matrix = np.column_stack((velocity_data.x_velocity, velocity_data.y_velocity, velocity_data.z_velocity))
                xyz_matrix_valid = xyz_matrix[velocity_data.xyz_validation_mask]
                if np.size(xyz_matrix_valid) == 0:
                    return None
                speed_array = np.linalg.norm(xyz_matrix_valid, axis=1)
                max_speed = np.round(np.max(speed_array), decimals=3)
                return max_speed
            case SpeedVariants.HORIZONTAL:
                xy_matrix = np.column_stack((velocity_data.x_velocity, velocity_data.y_velocity))
                xy_matrix_valid = xy_matrix[velocity_data.xy_validation_mask]
                if np.size(xy_matrix_valid) == 0:
                    return None
                speed_array = np.linalg.norm(xy_matrix_valid, axis=1)
                max_speed = np.round(np.max(speed_array), decimals=3)
                return max_speed
            case SpeedVariants.UP:
                z_velocity = velocity_data.z_velocity
                z_velocity_valid = z_velocity[velocity_data.z_validation_mask]
                if np.size(z_velocity_valid) == 0:
                    return None
                max_speed = np.round(-np.min(z_velocity_valid), decimals=3)
                return max_speed
            case SpeedVariants.DOWN:
                z_velocity = velocity_data.z_velocity
                z_velocity_valid = z_velocity[velocity_data.z_validation_mask]
                if np.size(z_velocity_valid) == 0:
                    return None
                max_speed = np.round(np.max(z_velocity_valid), decimals=3)
                return max_speed
            case _:
                raise ValueError

    @staticmethod
    def get_max_altitude_diff(log):
        try:
            vehicle_local_position = log.get_dataset("vehicle_local_position").data
            z_coordinates = vehicle_local_position["z"]
            z_validation_mask = vehicle_local_position["z_valid"].astype(bool)
        except (KeyError, IndexError, ValueError):
            return None
        z_valid = z_coordinates[z_validation_mask]
        if np.size(z_valid) == 0:
            return None
        min_z = np.min(z_valid)
        max_z = np.max(z_valid)
        max_altitude_diff = np.round(max_z - min_z, decimals = 3)
        return max_altitude_diff

    @staticmethod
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
        max_tilt_angle = np.round(np.rad2deg(np.max(tilt_array)), decimals=3)
        return max_tilt_angle


class GraphData:
    def __init__(self):
        self.x = None
        self.y = None
        self.z = None #array of values setting the colour from colour_range
        self.colour_range = None #a tuple with a pair of colour scale (c_min, c_max)
    def get_xyz(self, log, dataset, hor_field, ver_field, colour_field=None, colour_range=None):
        data = log.get_dataset(dataset).data
        x = data[hor_field]
        y = data[ver_field]
        if colour_field is not None:
            z = data[colour_field]
        else:
            z = None
        if hor_field == "timestamp":
            x = x / 1000000
        self.x = x
        self.y = y
        self.z = z
        self.colour_range = colour_range




