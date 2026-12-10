"""PC pusė: skaito Raspberry Pi siunčiamas eilutes per USB-UART keitiklį.
Naudojimas: python receive_uart.py --port /dev/ttyUSB0 (Windows: --port COM7)"""
import argparse
import datetime

import serial  # pyserial

ap = argparse.ArgumentParser()
ap.add_argument("--port", default="/dev/ttyUSB0")          # keitiklio prievadas
ap.add_argument("--baud", type=int, default=115200)        # turi sutapti su Pi
ap.add_argument("--out", default="results/pc_uart_received.txt")
args = ap.parse_args()

uart = serial.Serial(args.port, args.baud, timeout=1)       # 8N1 pagal nutylėjimą
with open(args.out, "w", encoding="ascii") as f:
    while True:
        raw = uart.readline()                                # laukia '\n'
        if not raw:
            continue                                         # 1 s be duomenų
        stamp = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"{stamp}  {raw.decode('ascii', errors='replace').strip()}"
        print(line, flush=True)                              # ekrane
        f.write(line + "\n")                                 # ir faile
        f.flush()
