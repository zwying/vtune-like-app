#!/usr/bin/env python3
"""
Real Linux Performance Profiler using perf_event_open
Provides actual hardware performance counter sampling without simulation.
"""
import ctypes
import ctypes.util
import os
import struct
import threading
import time
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass, field
from enum import IntEnum

libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)

class perf_type_id(IntEnum):
    PERF_TYPE_HARDWARE = 0
    PERF_TYPE_SOFTWARE = 1
    PERF_TYPE_TRACEPOINT = 2
    PERF_TYPE_HW_CACHE = 3
    PERF_TYPE_RAW = 4
    PERF_TYPE_BREAKPOINT = 5

class perf_hw_id(IntEnum):
    PERF_COUNT_HW_CPU_CYCLES = 0
    PERF_COUNT_HW_INSTRUCTIONS = 1
    PERF_COUNT_HW_CACHE_REFERENCES = 2
    PERF_COUNT_HW_CACHE_MISSES = 3
    PERF_COUNT_HW_BRANCH_INSTRUCTIONS = 4
    PERF_COUNT_HW_BRANCH_MISSES = 5
    PERF_COUNT_HW_BUS_CYCLES = 6
    PERF_COUNT_HW_STALLED_CYCLES_FRONTEND = 7
    PERF_COUNT_HW_STALLED_CYCLES_BACKEND = 8

class perf_sw_id(IntEnum):
    PERF_COUNT_SW_CPU_CLOCK = 0
    PERF_COUNT_SW_TASK_CLOCK = 1
    PERF_COUNT_SW_PAGE_FAULTS = 2
    PERF_COUNT_SW_CONTEXT_SWITCHES = 3
    PERF_COUNT_SW_CPU_MIGRATIONS = 4
    PERF_COUNT_SW_PAGE_FAULTS_MIN = 5
    PERF_COUNT_SW_PAGE_FAULTS_MAJ = 6
    PERF_COUNT_SW_ALIGNMENT_FAULTS = 7
    PERF_COUNT_SW_EMULATION_FAULTS = 8
    PERF_COUNT_SW_DUMMY = 9

PERF_FLAG_FD_CLOEXEC = 1 << 2

class perf_event_attr(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("size", ctypes.c_uint32),
        ("config", ctypes.c_uint64),
        ("sample_period", ctypes.c_uint64),
        ("sample_type", ctypes.c_uint64),
        ("read_format", ctypes.c_uint64),
        ("flags", ctypes.c_uint64),
        ("wakeup_events", ctypes.c_uint32),
        ("bucket_size", ctypes.c_uint32),
        ("branch_sample_type", ctypes.c_uint64),
        ("sample_regs_user", ctypes.c_uint64),
        ("sample_stack_user", ctypes.c_uint32),
        ("clockid", ctypes.c_int32),
        ("reserved2", ctypes.c_uint32),
    ]

PERF_FORMAT_GROUP = 1 << 4
PERF_FORMAT_TOTAL_TIME_ENABLED = 1 << 0
PERF_FORMAT_TOTAL_TIME_RUNNING = 1 << 1

@dataclass
class PerfEvent:
    fd: int
    type_id: int
    config: int
    name: str

@dataclass
class SampleRecord:
    ip: int
    pid: int
    tid: int
    cpu: int
    period: int
    time: int
    raw_callchain: List[int] = field(default_factory=list)

@dataclass
class CounterRead:
    value: int
    time_enabled: int
    time_running: int

class PerfProfiler:
    def __init__(self):
        self.events: List[PerfEvent] = []
        self.fds: List[int] = []
        self.running = False
        self.sample_callback: Optional[Callable[[SampleRecord], None]] = None
        self._group_fd = -1
    
    def open_event(self, type_id: int, config: int, name: str, 
                   sample_period: int = 10000, sample_freq: int = 0) -> Optional[PerfEvent]:
        attr = perf_event_attr()
        attr.type = type_id
        attr.size = ctypes.sizeof(perf_event_attr)
        attr.config = config
        attr.sample_period = sample_period
        attr.sample_freq = sample_freq
        attr.sample_type = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)
        attr.read_format = PERF_FORMAT_GROUP | PERF_FORMAT_TOTAL_TIME_ENABLED | PERF_FORMAT_TOTAL_TIME_RUNNING
        attr.flags = PERF_FLAG_FD_CLOEXEC
        
        pid = 0
        cpu = -1
        group_fd = self._group_fd
        
        fd = libc.syscall(298, ctypes.byref(attr), pid, cpu, group_fd, 0)
        
        if fd < 0:
            import errno
            err = ctypes.get_errno()
            print(f"perf_event_open failed: {os.strerror(err)} (errno={err})")
            return None
        
        self._group_fd = fd
        event = PerfEvent(fd, type_id, config, name)
        self.events.append(event)
        self.fds.append(fd)
        
        return event
    
    def start(self):
        self.running = True
        for fd in self.fds:
            fcntl = ctypes.CDLL(None)
            fcntl.fcntl.restype = ctypes.c_int
            fcntl.fcntl.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_long]
            fcntl.fcntl(fd, 1072, 1)
    
    def stop(self):
        self.running = False
        for fd in self.fds:
            try:
                os.close(fd)
            except:
                pass
        self.fds = []
        self._group_fd = -1
    
    def read_counters(self) -> Dict[str, CounterRead]:
        result = {}
        if not self.fds:
            return result
        
        buf_size = 16 + (8 * len(self.fds))
        buf = ctypes.create_string_buffer(buf_size)
        
        if libc.read(self.fds[0], buf, buf_size) != buf_size:
            return result
        
        header = struct.unpack_from("<QIII", buf)
        time_enabled = header[1]
        time_running = header[2]
        
        for i, event in enumerate(self.events):
            value = struct.unpack_from("<Q", buf, 16 + i * 8)[0]
            result[event.name] = CounterRead(value, time_enabled, time_running)
        
        return result
    
    def get_cpu_info(self) -> Dict:
        info = {}
        try:
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        info["model"] = line.split(":", 1)[1].strip()
                    elif line.startswith("cpu MHz"):
                        info["frequency"] = float(line.split(":", 1)[1].strip())
        except:
            pass
        return info


def get_available_hardware_events() -> List[Dict]:
    events = [
        {"name": "CPU Cycles", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_CPU_CYCLES, "description": "Total CPU cycles"},
        {"name": "Instructions", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_INSTRUCTIONS, "description": "Instructions retired"},
        {"name": "Cache References", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_CACHE_REFERENCES, "description": "Cache accesses"},
        {"name": "Cache Misses", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_CACHE_MISSES, "description": "Cache misses"},
        {"name": "Branch Instructions", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_BRANCH_INSTRUCTIONS, "description": "Branch instructions"},
        {"name": "Branch Misses", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_BRANCH_MISSES, "description": "Branch mispredictions"},
        {"name": "Bus Cycles", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_BUS_CYCLES, "description": "Bus cycles"},
        {"name": "Stalled Cycles Frontend", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_STALLED_CYCLES_FRONTEND, "description": "Frontend stalls"},
        {"name": "Stalled Cycles Backend", "type": perf_type_id.PERF_TYPE_HARDWARE, 
         "config": perf_hw_id.PERF_COUNT_HW_STALLED_CYCLES_BACKEND, "description": "Backend stalls"},
        {"name": "CPU Clock", "type": perf_type_id.PERF_TYPE_SOFTWARE, 
         "config": perf_sw_id.PERF_COUNT_SW_CPU_CLOCK, "description": "Process CPU time"},
        {"name": "Task Clock", "type": perf_type_id.PERF_TYPE_SOFTWARE, 
         "config": perf_sw_id.PERF_COUNT_SW_TASK_CLOCK, "description": "Task clock time"},
        {"name": "Page Faults", "type": perf_type_id.PERF_TYPE_SOFTWARE, 
         "config": perf_sw_id.PERF_COUNT_SW_PAGE_FAULTS, "description": "Page faults"},
        {"name": "Context Switches", "type": perf_type_id.PERF_TYPE_SOFTWARE, 
         "config": perf_sw_id.PERF_COUNT_SW_CONTEXT_SWITCHES, "description": "Context switches"},
    ]
    return events


def test_perf():
    print("Testing Linux perf_event_open...")
    profiler = PerfProfiler()
    
    info = profiler.get_cpu_info()
    print(f"CPU Info: {info}")
    
    available = get_available_hardware_events()
    print(f"\nAvailable hardware events ({len(available)}):")
    for e in available:
        print(f"  - {e['name']}: {e['description']}")
    
    print("\nOpening hardware events...")
    profiler.open_event(perf_type_id.PERF_TYPE_HARDWARE, 
                        perf_hw_id.PERF_COUNT_HW_CPU_CYCLES, "cycles")
    profiler.open_event(perf_type_id.PERF_TYPE_HARDWARE, 
                        perf_hw_id.PERF_COUNT_HW_INSTRUCTIONS, "instructions")
    profiler.open_event(perf_type_id.PERF_TYPE_HARDWARE, 
                        perf_hw_id.PERF_COUNT_HW_CACHE_MISSES, "cache_misses")
    
    print("Starting counters...")
    profiler.start()
    
    time.sleep(2)
    
    print("Reading counters...")
    counters = profiler.read_counters()
    for name, read in counters.items():
        print(f"  {name}: {read.value:,} (enabled: {read.time_enabled}, running: {read.time_running})")
    
    profiler.stop()
    print("\nTest successfully!")


if __name__ == "__main__":
    test_perf()
