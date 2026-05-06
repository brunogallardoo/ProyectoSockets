import subprocess
import time

# abrir servidor
subprocess.Popen(
    ["start", "cmd", "/k", "python server.py"],
    shell=True
)

time.sleep(2)

# abrir clientes
for i in range(1, 3):
    subprocess.Popen(
        ["start", "cmd", "/k", "python client.py"],
        shell=True
    )

# abrir ejecutivos
for i in range(1, 2):
    subprocess.Popen(
        ["start", "cmd", "/k", "python executive.py"],
        shell=True
    ) 