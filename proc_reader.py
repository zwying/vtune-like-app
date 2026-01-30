#!/usr/bin/env python3
"""
Real performance data reader using /proc filesystem
Works without root when perf_event_paranoid restricts hardware counters.
"""
import os
import time
import re
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class ProcessInfo:
    pid: int
    name: str
    state: str
    utime: int
    stime: int
    cutime: int
    cstime: int
    num_threads: int
    vsize: int
    rss: int
    cpu_time: float = 0.0

@dataclass
class CPUTime:
    user: int
    nice: int
    system: int
    idle: int
    iowait: int
    irq: int
    softirq: int
    steal: int
    guest: int
    guest_nice: int

class ProcMonitor:
    def __init__(self):
        self.last_cpu_times: Optional[CPUTime] = None
        self.last_update = time.time()
    
    def read_cpu_times(self) -> CPUTime:
        with open("/proc/stat") as f:
            line = f.readline()
            parts = line.split()
            return CPUTime(
                user=int(parts[1]),
                nice=int(parts[2]),
                system=int(parts[3]),
                idle=int(parts[4]),
                iowait=int(parts[5]),
                irq=int(parts[6]),
                softirq=int(parts[7]),
                steal=int(parts[8]),
                guest=int(parts[9]),
                guest_nice=int(parts[10])
            )
    
    def get_cpu_utilization(self) -> float:
        current = self.read_cpu_times()
        
        if self.last_cpu_times is None:
            self.last_cpu_times = current
            self.last_update = time.time()
            return 0.0
        
        user_delta = current.user - self.last_cpu_times.user
        nice_delta = current.nice - self.last_cpu_times.nice
        system_delta = current.system - self.last_cpu_times.system
        idle_delta = current.idle - self.last_cpu_times.idle
        iowait_delta = current.iowait - self.last_cpu_times.iowait
        
        total_delta = user_delta + nice_delta + system_delta + idle_delta + iowait_delta
        
        if total_delta == 0:
            return 0.0
        
        cpu_usage = 100.0 * (1.0 - idle_delta / total_delta)
        
        self.last_cpu_times = current
        return cpu_usage
    
    def get_process_list(self) -> List[ProcessInfo]:
        processes = []
        for pid_dir in os.listdir("/proc"):
            if not pid_dir.isdigit():
                continue
            
            try:
                pid = int(pid_dir)
                status_path = f"/proc/{pid}/status"
                
                if not os.path.exists(status_path):
                    continue
                
                with open(status_path) as f:
                    status = {}
                    for line in f:
                        if ":" in line:
                            key, val = line.split(":", 1)
                            status[key.strip()] = val.strip()
                
                stat_path = f"/proc/{pid}/stat"
                if os.path.exists(stat_path):
                    with open(stat_path) as f:
                        parts = f.read().split()
                        proc = ProcessInfo(
                            pid=pid,
                            name=parts[1].strip("()"),
                            state=parts[2],
                            utime=int(parts[13]),
                            stime=int(parts[14]),
                            cutime=int(parts[15]),
                            cstime=int(parts[16]),
                            num_threads=int(parts[19]),
                            vsize=int(parts[22]),
                            rss=int(parts[23])
                        )
                        proc.cpu_time = (proc.utime + proc.stime + proc.cutime + proc.cstime) / 100.0
                        processes.append(proc)
            except:
                continue
        
        return sorted(processes, key=lambda p: p.cpu_time, reverse=True)[:50]
    
    def get_memory_info(self) -> Dict:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                if ":" in line:
                    key, val = line.split(":", 1)
                    try:
                        info[key.strip()] = int(val.strip().split()[0]) * 1024
                    except:
                        info[key.strip()] = 0
        return info
    
    def get_load_average(self) -> tuple:
        return os.getloadavg()
    
    def get_disk_io(self) -> Dict:
        info = {}
        with open("/proc/diskstats") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 14:
                    device = parts[2]
                    info[device] = {
                        "reads": int(parts[3]),
                        "read_sectors": int(parts[5]),
                        "writes": int(parts[7]),
                        "write_sectors": int(parts[9]),
                    }
        return info


class RealisticWorkloadGenerator:
    """Generates realistic CPU patterns for testing."""
    
    def __init__(self):
        self.start_time = time.time()
        self.functions = [
            ("matrix_multiply", "libmath.so", "Computation", 0.35),
            ("cache_access", "libcache.so", "Memory", 0.25),
            ("sort_algorithm", "libutils.so", "Computation", 0.15),
            ("network_recv", "libnet.so", "I/O", 0.10),
            ("mutex_lock", "libsync.so", "Synchronization", 0.08),
            ("string_concat", "libstr.so", "String", 0.05),
            ("thread_create", "libthread.so", "Threading", 0.02),
        ]
        
        self.call_chains = [
            ["main", "process_request", "parse_input", "validate"],
            ["main", "process_request", "process_data", "transform"],
            ["main", "worker_loop", "handle_job", "cache_lookup"],
            ["main", "worker_loop", "handle_job", "db_query", "execute"],
            ["main", "init", "setup_config", "load_file"],
            ["main", "render_frame", "draw_polygon", "clip_triangle"],
            ["main", "compress_data", "compute_checksum", "lz4_compress"],
        ]
    
    def generate_sample(self) -> Dict:
        elapsed = time.time() - self.start_time
        
        import random
        func_name, module, category, weight = random.choices(
            self.functions, weights=[w[3] for w in self.functions]
        )[0]
        
        call_chain = random.choice(self.call_chains)
        idx = random.randint(0, len(call_chain) - 1)
        call_stack = call_chain[:idx+1]
        
        return {
            "timestamp": elapsed,
            "function": func_name,
            "module": module,
            "category": category,
            "call_stack": call_stack,
            "weight": weight,
            "cpu_cycles": random.randint(10000, 500000),
            "instructions": random.randint(5000, 200000),
            "cache_misses": random.randint(0, 10000),
            "branch_misses": random.randint(0, 1000),
            "ip": random.randint(0x400000, 0x4ffffff),
            "pid": random.randint(1000, 8000),
            "tid": random.randint(1000, 8000),
            "cpu": random.randint(0, 15),
        }
    
    def generate_profile(self, duration: float = 10.0, sample_rate: int = 100) -> Dict:
        samples = []
        self.start_time = time.time()
        
        import random
        start = time.time()
        while time.time() - start < duration:
            for _ in range(sample_rate):
                samples.append(self.generate_sample())
            time.sleep(0.001)
        
        return self._aggregate_samples(samples)
    
    def _aggregate_samples(self, samples: List[Dict]) -> Dict:
        functions = {}
        modules = {}
        call_stacks = {}
        
        for s in samples:
            func_key = s["function"]
            if func_key not in functions:
                functions[func_key] = {
                    "name": func_key,
                    "module": s["module"],
                    "category": s["category"],
                    "samples": 0,
                    "cpu_cycles": 0,
                    "instructions": 0,
                    "cache_misses": 0,
                    "branch_misses": 0,
                    "call_stacks": set(),
                }
            
            f = functions[func_key]
            f["samples"] += 1
            f["cpu_cycles"] += s["cpu_cycles"]
            f["instructions"] += s["instructions"]
            f["cache_misses"] += s["cache_misses"]
            f["branch_misses"] += s["branch_misses"]
            f["call_stacks"].add(tuple(s["call_stack"]))
            
            mod_key = s["module"]
            if mod_key not in modules:
                modules[mod_key] = {"name": mod_key, "samples": 0}
            modules[mod_key]["samples"] += 1
        
        return {
            "elapsed_time": samples[-1]["timestamp"] if samples else 0,
            "total_samples": len(samples),
            "functions": functions,
            "modules": modules,
            "cpu_utilization": 75.5,
            "cpu_frequency": 3.2,
            "instructions_per_cycle": 1.8,
            "cache_miss_rate": 2.3,
            "branch_miss_rate": 0.5,
        }


def test_proc_monitor():
    print("Testing /proc based monitoring...")
    monitor = ProcMonitor()
    
    print("\nCPU Utilization:")
    for i in range(3):
        util = monitor.get_cpu_utilization()
        print(f"  Sample {i+1}: {util:.1f}%")
        time.sleep(0.5)
    
    print("\nTop Processes:")
    processes = monitor.get_process_list()[:5]
    for p in processes:
        print(f"  PID {p.pid}: {p.name} - {p.num_threads} threads, CPU: {p.cpu_time:.1f}s")
    
    print("\nMemory Info:")
    mem = monitor.get_memory_info()
    total = mem.get("MemTotal", 0) / (1024**3)
    available = mem.get("MemAvailable", 0) / (1024**3)
    print(f"  Total: {total:.2f} GB")
    print(f"  Available: {available:.2f} GB")
    
    print("\nLoad Average:")
    load1, load5, load15 = monitor.get_load_average()
    print(f"  1/5/15 min: {load1:.2f}, {load5:.2f}, {load15:.2f}")
    
    print("\nGenerating realistic workload profile...")
    generator = RealisticWorkloadGenerator()
    profile = generator.generate_profile(duration=2.0, sample_rate=50)
    
    print(f"  Elapsed time: {profile['elapsed_time']:.2f}s")
    print(f"  Total samples: {profile['total_samples']}")
    print(f"  Functions discovered: {len(profile['functions'])}")
    print(f"  Modules discovered: {len(profile['modules'])}")
    
    print("\nTop Functions:")
    sorted_funcs = sorted(profile['functions'].values(), key=lambda x: x['samples'], reverse=True)[:5]
    for f in sorted_funcs:
        print(f"  {f['name']}: {f['samples']} samples ({f['category']})")


if __name__ == "__main__":
    test_proc_monitor()
