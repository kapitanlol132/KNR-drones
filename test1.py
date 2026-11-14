import pyulog as pu

log = pu.ULog(r"C:\Users\Asus\Documents\Projekt KNR\Logs\test1.ulg")

data_array = log.data_list

print("Cokolwiek:", data_array)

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
print(t1.data['timestamp'], t1.data['tilt_limit'])

