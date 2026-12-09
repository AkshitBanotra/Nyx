#!/usr/bin/env python3

import os
import psutil
import json
import subprocess
from pathlib import Path
import time
import threading
from filelock import FileLock
import threading

class Timer:

    def __init__(self):

        self.running = False

    def start(self, duration):

        self.running = True
        for _ in range(duration):
            if not self.running: # cancelled
                return False
            time.sleep(1)
        return True

    def cancel(self):

        self.running = False

    def test_cancel(self):
        input()
        self.cancel()

class ResourceManager:
    
    def __init__(self):
        
        parent = Path(__file__).resolve().parent.parent

        self.json_path = parent / "config.json"
        self.lock = FileLock(parent / "config.json.lock")
        self.threshold_ram = 75
        self.threshold_vram = 87
        self.threshold_cpu = 80

        # wake side...

        self.nyx_vram = 81 # calculated vram for my setup currently. (maybe in future will make it dynamic but idk -_-)
        self.wake_margin = 2 # (%) under the sleep line after waking (for safety)
        self.wake_cpu = 50
        self.wake_ram = 60

    def current_cpu(self):

        cpu_usage = psutil.cpu_percent(interval=0.5)

        return cpu_usage
    
    def current_ram(self):

        ram_info = psutil.virtual_memory()
        ram_used = ram_info.percent

        return ram_used
    
    def current_vram(self):

        result = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, check=True)

        values = []
        for value in result.stdout.split(","):
            values.append(value.strip())

        used, total = map(float, values)

        vram_perc = (used / total) * 100

        return vram_perc

    def _write(self, data):

        tmp = self.json_path.with_name(f"config.{os.getpid()}.{threading.get_ident()}.tmp")
        with open(tmp, "w") as f:
            json.dump(data, f, indent=4)
        os.replace(tmp, self.json_path)

    def res_pressure_high_response(self, data):

        data["res_high"]  = True
        self._write(data)
        return True

    def res_pressure_low_response(self, data):

        data["res_high"]  = False
        self._write(data)
        return False

    def res_state(self):

        with open(self.json_path, "r") as f:
            data = json.load(f)

        high = (
                self.current_cpu() >= self.threshold_cpu
                or self.current_ram() >= self.threshold_ram
                or self.current_vram() >= self.threshold_vram
        )

        if data.get("res_high") != high:
            if high:
                self.res_pressure_high_response(data)
            else:
                self.res_pressure_low_response(data)

        return high

    def res_calm(self):

        headroom = self.threshold_vram - (self.current_vram() + self.nyx_vram)
        
        print(f"headroom: {headroom:.1f}")   # uncomment to watch the numbers

        return (
                self.current_cpu() <= self.wake_cpu
                and self.current_ram() <= self.wake_ram
                and headroom >= self.wake_margin
        )

if __name__ == "__main__":
    resource_manager = ResourceManager()
    #print(resource_manager.res_state())
    #timer = Timer()
    #thread = threading.Thread(target=timer.test_cancel)
    #thread.start()
    #timer.start(5)
    while True:
        resource_manager.res_calm()
        print(resource_manager.res_calm())
        time.sleep(2)
