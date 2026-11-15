import pyulog as pu
from pyulog.px4 import PX4ULog

log = pu.ULog(r"C:\Users\lagod\Downloads\063b8127-3eef-4981-9ebe-f93d109afbb0.ulg")
px4_log = PX4ULog(log)
data_array = log.data_list

print("Lista danych:", data_array)

print(f"W liście jest {len(data_array)} rzeczy")
counter = 0
for i in data_array:
    print(i.name)
    print(i.multi_id)
    if i.name == "takeoff_status":
        print(counter)
        break
    counter += 1
t1 = data_array[104]
print(data_array[104].name)
print(type(t1.data))
print(t1.data.keys())
print(t1.data['timestamp'])

#print(log.get_dataset("estimator_states").data)
print(log.msg_info_dict)

print(log.initial_parameters.get("SYS_AUTOSTART"))
print(log.initial_parameters.get("LND_FLIGHT_T_HI"))
print(log.initial_parameters.get("LND_FLIGHT_T_LO"))
