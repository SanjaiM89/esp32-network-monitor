#!/usr/bin/env python3
"""Read the ESP32 serial console for a given number of seconds.

Usage: python scripts/serial_monitor.py /dev/ttyUSB0 [seconds] [baud]
"""
import sys
import time

import serial


def main() -> int:
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
    seconds = int(sys.argv[2]) if len(sys.argv) > 2 else 15
    baud = int(sys.argv[3]) if len(sys.argv) > 3 else 115200

    ser = serial.Serial(port, baud, timeout=0.5)
    ser.setDTR(False)
    ser.setRTS(True)
    time.sleep(0.1)
    ser.setRTS(False)
    deadline = time.time() + seconds
    print(f"--- serial {port} @ {baud} for {seconds}s ---")
    try:
        while time.time() < deadline:
            data = ser.readline()
            if data:
                sys.stdout.write(data.decode(errors="replace"))
                sys.stdout.flush()
    finally:
        ser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
