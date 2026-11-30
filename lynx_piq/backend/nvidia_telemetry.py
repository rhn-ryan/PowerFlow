from __future__ import annotations

import csv
from dataclasses import dataclass

from .base import BackendError
from .command import has_command, run_command


@dataclass(frozen=True)
class NvidiaProcess:
    name: str
    pid: int
    memory: str


@dataclass(frozen=True)
class NvidiaReading:
    temperature_c: int
    utilization_percent: int
    memory_used_mib: int
    memory_total_mib: int
    power_w: float
    processes: list[NvidiaProcess]


class NvidiaTelemetry:
    def read(self) -> NvidiaReading | None:
        if not has_command("nvidia-smi"):
            return None
        try:
            raw = run_command(["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw", "--format=csv,noheader,nounits"])
            row = next(csv.reader([raw], skipinitialspace=True))
            proc_raw = run_command(["nvidia-smi", "--query-compute-apps=process_name,pid,used_memory", "--format=csv,noheader"])
            procs = []
            for p in csv.reader(proc_raw.splitlines(), skipinitialspace=True):
                if len(p) >= 3:
                    procs.append(NvidiaProcess(p[0].strip('"'), int(p[1]), p[2]))
            return NvidiaReading(int(row[0]), int(row[1]), int(row[2]), int(row[3]), float(row[4]), procs)
        except (BackendError, ValueError, IndexError, StopIteration):
            return None
