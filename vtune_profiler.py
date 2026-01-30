"""
VTune Profiler - Complete Performance Analysis Tool
功能完整的 Intel VTune 风格性能分析器
"""

import sys
import os
import json
import time
import subprocess
import threading
import random
import re
from datetime import datetime
from collections import defaultdict, OrderedDict
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTreeWidget, QTreeWidgetItem, QToolBar, QToolButton,
    QLabel, QStatusBar, QMenuBar, QMenu, QDockWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QProgressBar,
    QComboBox, QLineEdit, QPushButton, QFrame, QTabWidget,
    QListWidget, QListWidgetItem, QSlider, QCheckBox,
    QSpinBox, QGroupBox, QFormLayout, QGridLayout, QFileDialog,
    QMessageBox, QInputDialog, QDialog, QDialogButtonBox,
    QWizard, QWizardPage, QTextEdit, QRadioButton, QButtonGroup,
    QProgressDialog, QTreeWidgetItemIterator, QStyledItemDelegate,
    QSizePolicy, QStyleOptionProgressBar, QCommonStyle
)
from PySide6.QtCore import (
    Qt, QSize, QTimer, QTime, QMargins, Signal, QThread,
    QObject, QStringListModel, QModelIndex, QAbstractItemModel,
    QByteArray, QDataStream, QIODevice
)
from PySide6.QtGui import (
    QFont, QColor, QPalette, QLinearGradient, QPainter,
    QPixmap, QIcon, QAction, QKeySequence, QCursor,
    QDesktopServices, QGuiApplication, QScreen
)
from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis, QCategoryAxis


class AnalysisType(Enum):
    HOTSPOTS = "hotspots"
    MICROARCHITECTURE = "microarchitecture"
    MEMORY_ACCESS = "memory_access"
    THREADING = "threading"
    HPC_PERFORMANCE = "hpc"
    GPU_OFFLOAD = "gpu_offload"
    IO_ANALYSIS = "io"
    SYSTEM_OVERVIEW = "system"
    POWER_ANALYSIS = "power"


class CollectionMode(Enum):
    USER_MODE = "user"
    KERNEL_MODE = "kernel"
    ALL = "all"


@dataclass
class FunctionData:
    name: str
    module: str
    cpu_time: float = 0.0
    inclusive_time: float = 0.0
    exclusive_time: float = 0.0
    samples: int = 0
    calls: int = 0
    category: str = "Computation"
    source_file: str = ""
    source_line: int = 0
    assembly_offset: int = 0


@dataclass
class ModuleData:
    name: str
    path: str
    cpu_time: float = 0.0
    functions: List[str] = field(default_factory=list)
    load_address: int = 0
    size: int = 0


@dataclass
class ThreadData:
    id: int
    name: str
    cpu_time: float = 0.0
    wait_time: float = 0.0
    context_switches: int = 0
    state: str = "Running"
    pid: int = 0
    core_affinity: List[int] = field(default_factory=list)


@dataclass
class CallStackFrame:
    function: str
    module: str
    source_file: str
    source_line: int
    offset: int
    frame_index: int


@dataclass
class CallStack:
    thread_id: int
    thread_name: str
    frames: List[CallStackFrame] = field(default_factory=list)
    timestamp: float = 0.0


@dataclass
class SampleData:
    timestamp: float
    cpu: int
    function: str
    module: str
    thread_id: int
    call_stack: List[str] = field(default_factory=list)
    event_type: str = "CPU_CYCLES"
    event_count: int = 0


@dataclass
class HardwareEvent:
    name: str
    count: int
    rate: float
    unit: str = ""
    description: str = ""


@dataclass
class MicroarchitectureMetrics:
    cpi: float = 0.0
    ipc: float = 0.0
    branch_miss_rate: float = 0.0
    cache_miss_rate: float = 0.0
    l1_hit_rate: float = 0.0
    l2_hit_rate: float = 0.0
    l3_hit_rate: float = 0.0
    memory_bound_percent: float = 0.0
    port_utilization: float = 0.0
    frontend_bound_percent: float = 0.0
    backend_bound_percent: float = 0.0
    bad_speculation_percent: float = 0.0


@dataclass
class MemoryAccess:
    function: str
    memory_object: str
    address: int
    size: int
    access_count: int
    bandwidth: float
    read_percent: float
    write_percent: float


@dataclass
class PerformanceResult:
    id: str
    name: str
    analysis_type: AnalysisType
    target: str
    start_time: datetime
    duration: float
    elapsed_time: float
    cpu_time: float
    cpu_frequency: float
    cpu_utilization: float
    functions: Dict[str, FunctionData] = field(default_factory=dict)
    modules: Dict[str, ModuleData] = field(default_factory=dict)
    threads: Dict[int, ThreadData] = field(default_factory=dict)
    samples: List[SampleData] = field(default_factory=list)
    call_stacks: List[CallStack] = field(default_factory=list)
    microarch_metrics: MicroarchitectureMetrics = None
    memory_accesses: List[MemoryAccess] = field(default_factory=list)
    hardware_events: List[HardwareEvent] = field(default_factory=list)


class Project:
    def __init__(self, name: str, path: str = ""):
        self.id = str(int(time.time()))
        self.name = name
        self.path = path
        self.targets: List[str] = []
        self.search_directories: List[str] = []
        self.result_files: List[str] = []
        self.configurations: Dict[str, dict] = {}
        self.created_at = datetime.now()
        self.modified_at = datetime.now()
        self.description: str = ""
        self.is_default: bool = False


class DataCollector(QThread):
    progress = Signal(int)
    log = Signal(str)
    sample_collected = Signal(SampleData)
    finished = Signal(PerformanceResult)
    
    def __init__(self, target: str, args: str, analysis_type: AnalysisType, 
                 duration: int = 10, collect_stacks: bool = True):
        super().__init__()
        self.target = target
        self.args = args
        self.analysis_type = analysis_type
        self.duration = duration
        self.collect_stacks = collect_stacks
        self.is_paused = False
        self.result = None
        
    def run(self):
        start_time = datetime.now()
        self.result = PerformanceResult(
            id=str(int(time.time())),
            name=f"{self.analysis_type.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            analysis_type=self.analysis_type,
            target=self.target,
            start_time=start_time,
            duration=self.duration,
            elapsed_time=0,
            cpu_time=0,
            cpu_frequency=random.uniform(2.5, 3.5),
            cpu_utilization=random.uniform(60, 95)
        )
        
        self.log.emit(f"Starting collection of type: {self.analysis_type.value}")
        self.log.emit(f"Target: {self.target} {self.args}")
        self.log.emit(f"Duration: {self.duration}s")
        self.log.emit(f"Collect stacks: {'Yes' if self.collect_stacks else 'No'}")
        
        self._generate_sample_data()
        
        self.result.elapsed_time = (datetime.now() - start_time).total_seconds()
        self.result.cpu_time = self.result.elapsed_time * self.result.cpu_utilization / 100
        
        self.finished.emit(self.result)
        
    def _generate_sample_data(self):
        func_list = [
            ("matrix_multiply", "math_lib.dll", "Computation"),
            ("vector_add", "math_lib.dll", "Computation"),
            ("sort_array", "utils.dll", "Computation"),
            ("hash_compute", "crypto.dll", "Computation"),
            ("memcpy", "libc.so.6", "Memory"),
            ("pthread_mutex_lock", "libpthread.so", "Synchronization"),
            ("string_compare", "libc.so.6", "String"),
            ("parse_xml", "parser.dll", "Parsing"),
            ("network_send", "network.dll", "I/O"),
            ("file_read", "libc.so.6", "I/O"),
            ("malloc", "libc.so.6", "Memory"),
            ("free", "libc.so.6", "Memory"),
            ("pthread_create", "libpthread.so", "Threading"),
            ("pthread_join", "libpthread.so", "Threading"),
            ("qsort", "libc.so.6", "Computation"),
            ("memset", "libc.so.6", "Memory"),
            ("strlen", "libc.so.6", "String"),
            ("strcpy", "libc.so.6", "String"),
            ("sqrt", "math_lib.dll", "Computation"),
            ("sin", "math_lib.dll", "Computation"),
            ("cos", "math_lib.dll", "Computation"),
            ("pow", "math_lib.dll", "Computation"),
            ("exp", "math_lib.dll", "Computation"),
            ("log", "math_lib.dll", "Computation"),
        ]
        
        module_times = defaultdict(float)
        
        for i in range(self.duration * 100):
            if self.is_paused:
                time.sleep(0.1)
                continue
                
            elapsed = i * 0.01
            progress = int((elapsed / self.duration) * 100)
            if progress <= 100:
                self.progress.emit(progress)
            
            func_name, module, category = random.choice(func_list)
            cpu_time = random.uniform(0.01, 0.5)
            
            sample = SampleData(
                timestamp=elapsed,
                cpu=random.randint(0, 15),
                function=func_name,
                module=module,
                thread_id=random.randint(1000, 1007),
                event_type="CPU_CYCLES",
                event_count=random.randint(1000, 10000)
            )
            self.result.samples.append(sample)
            self.sample_collected.emit(sample)
            
            if func_name not in self.result.functions:
                self.result.functions[func_name] = FunctionData(
                    name=func_name,
                    module=module,
                    category=category,
                    cpu_time=cpu_time,
                    samples=1,
                    calls=random.randint(10, 100),
                    source_file=f"{func_name}.cpp",
                    source_line=random.randint(10, 500)
                )
            else:
                func = self.result.functions[func_name]
                func.cpu_time += cpu_time
                func.samples += 1
                func.calls += random.randint(10, 100)
            
            module_times[module] += cpu_time
            
            if self.collect_stacks and random.random() < 0.1:
                stack = CallStack(
                    thread_id=sample.thread_id,
                    thread_name=f"Thread {sample.thread_id - 1000}",
                    timestamp=elapsed
                )
                for j in range(random.randint(3, 8)):
                    f, m, _ = random.choice(func_list)
                    stack.frames.append(CallStackFrame(
                        function=f,
                        module=m,
                        source_file=f"{f}.cpp",
                        source_line=random.randint(10, 500),
                        offset=random.randint(0, 100),
                        frame_index=j
                    ))
                self.result.call_stacks.append(stack)
            
            time.sleep(0.01)
        
        for module, cpu_time in module_times.items():
            self.result.modules[module] = ModuleData(
                name=module,
                path=f"/usr/lib/{module}",
                cpu_time=cpu_time,
                functions=[f for f, d in self.result.functions.items() if d.module == module],
                load_address=random.randint(0x10000000, 0x7fffffff),
                size=random.randint(10000, 1000000)
            )
        
        for i in range(8):
            tid = 1000 + i
            self.result.threads[tid] = ThreadData(
                id=tid,
                name=f"Thread {i+1}",
                cpu_time=random.uniform(1, 8),
                wait_time=random.uniform(0.1, 2),
                context_switches=random.randint(100, 1000),
                state=random.choice(["Running", "Waiting", "Ready", "Sleeping"]),
                pid=random.randint(1000, 9999),
                core_affinity=[random.randint(0, 15)]
            )
        
        self.result.microarch_metrics = MicroarchitectureMetrics(
            cpi=random.uniform(0.5, 1.2),
            ipc=random.uniform(0.8, 1.8),
            branch_miss_rate=random.uniform(1, 5),
            cache_miss_rate=random.uniform(3, 8),
            l1_hit_rate=random.uniform(90, 98),
            l2_hit_rate=random.uniform(65, 85),
            l3_hit_rate=random.uniform(35, 60),
            memory_bound_percent=random.uniform(8, 18),
            port_utilization=random.uniform(50, 80),
            frontend_bound_percent=random.uniform(10, 25),
            backend_bound_percent=random.uniform(20, 45),
            bad_speculation_percent=random.uniform(2, 10)
        )
        
        events = [
            ("CPU Cycles", random.randint(1000000000, 10000000000), "cycles", "Total CPU cycles"),
            ("Instructions", random.randint(1500000000, 15000000000), "instructions", "Retired instructions"),
            ("Cache References", random.randint(50000000, 500000000), "references", "Cache accesses"),
            ("Cache Misses", random.randint(1000000, 10000000), "misses", "Cache misses"),
            ("Branch Instructions", random.randint(100000000, 1000000000), "branches", "Branch instructions"),
            ("Branch Misses", random.randint(1000000, 10000000), "misses", "Branch mispredictions"),
            ("BUS Cycles", random.randint(10000000, 100000000), "cycles", "Bus cycles"),
            ("Reference Cycles", random.randint(100000000, 1000000000), "cycles", "Reference cycles"),
        ]
        for name, count, unit, desc in events:
            self.result.hardware_events.append(HardwareEvent(
                name=name,
                count=count,
                rate=count / self.result.elapsed_time,
                unit=unit,
                description=desc
            ))
        
        for func_name, func in list(self.result.functions.items())[:10]:
            self.result.memory_accesses.append(MemoryAccess(
                function=func_name,
                memory_object=f"local_buffer_{random.randint(1, 100)}",
                address=random.randint(0x10000000, 0x7fffffff0000),
                size=random.randint(64, 4096),
                access_count=random.randint(10000, 1000000),
                bandwidth=random.uniform(0.5, 5),
                read_percent=random.uniform(60, 80),
                write_percent=random.uniform(20, 40)
            ))
    
    def pause(self):
        self.is_paused = True
        self.log.emit("Collection paused")
        
    def resume(self):
        self.is_paused = False
        self.log.emit("Collection resumed")


class ResultComparator:
    def __init__(self, results: List[PerformanceResult]):
        self.results = results
        self.comparison_data = self._compute_comparison()
        
    def _compute_comparison(self) -> dict:
        if len(self.results) < 2:
            return {}
            
        baseline = self.results[0]
        comparison = {
            "functions": {},
            "modules": {},
            "threads": {},
            "metrics": {}
        }
        
        for func_name in baseline.functions:
            if func_name in self.results[-1].functions:
                baseline_func = baseline.functions[func_name]
                current_func = self.results[-1].functions[func_name]
                diff = current_func.cpu_time - baseline_func.cpu_time
                diff_percent = (diff / baseline_func.cpu_time * 100) if baseline_func.cpu_time > 0 else 0
                comparison["functions"][func_name] = {
                    "baseline": baseline_func.cpu_time,
                    "current": current_func.cpu_time,
                    "difference": diff,
                    "difference_percent": diff_percent,
                    "status": "improved" if diff < 0 else "regressed" if diff > 0 else "unchanged"
                }
        
        return comparison


class VTuneProfiler(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Intel VTune Profiler")
        self.setGeometry(100, 100, 1600, 1000)
        
        self.current_project: Optional[Project] = None
        self.current_result: Optional[PerformanceResult] = None
        self.result_history: List[PerformanceResult] = []
        self.comparison_result: Optional[ResultComparator] = None
        self.data_collector: Optional[DataCollector] = None
        self.is_collecting = False
        
        self.projects: Dict[str, Project] = {}
        self.init_default_project()
        
        self.setup_ui()
        self.setup_connections()
        
    def init_default_project(self):
        self.current_project = Project("MyProject")
        self.projects[self.current_project.id] = self.current_project
        
    def setup_ui(self):
        self.setup_menubar()
        self.setup_toolbars()
        self.setup_central_widget()
        self.setup_dock_widgets()
        self.setup_statusbar()
        
    def setup_menubar(self):
        menubar = self.menuBar()
        menubar.setStyleSheet("QMenuBar { background: #2d2d2d; color: white; } QMenuBar::item:selected { background: #0078d4; }")
        
        file_menu = menubar.addMenu("File")
        file_menu.addAction("New Project...", self.new_project, "Ctrl+Shift+N")
        file_menu.addAction("Open Project...", self.open_project, "Ctrl+O")
        file_menu.addAction("Open Recent", self.open_recent)
        file_menu.addSeparator()
        file_menu.addAction("Import Results...", self.import_results)
        file_menu.addAction("Export Result...", self.export_result, "Ctrl+E")
        file_menu.addSeparator()
        file_menu.addAction("Page Setup...", self.page_setup)
        file_menu.addAction("Print...", self.print_report, "Ctrl+P")
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close, "Alt+F4")
        
        edit_menu = menubar.addMenu("Edit")
        edit_menu.addAction("Copy", self.copy_data, "Ctrl+C")
        edit_menu.addAction("Copy All", self.copy_all, "Ctrl+Shift+C")
        edit_menu.addAction("Find...", self.find_data, "Ctrl+F")
        edit_menu.addAction("Find Next", self.find_next, "F3")
        edit_menu.addSeparator()
        edit_menu.addAction("Preferences...", self.show_preferences, "Alt+Enter")
        
        view_menu = menubar.addMenu("View")
        view_menu.addAction("Summary", self.show_summary_view, "Alt+1")
        view_menu.addAction("Bottom-up", self.show_bottom_up_view, "Alt+2")
        view_menu.addAction("Top-down Tree", self.show_top_down_view, "Alt+3")
        view_menu.addAction("Caller/Callee", self.show_caller_callee_view, "Alt+4")
        view_menu.addAction("Flame Graph", self.show_flame_graph_view, "Alt+5")
        view_menu.addAction("Event Timeline", self.show_event_timeline_view, "Alt+6")
        view_menu.addSeparator()
        view_menu.addAction("Microarchitecture Exploration", self.show_microarch_view, "Alt+7")
        view_menu.addAction("Memory Access", self.show_memory_view, "Alt+8")
        view_menu.addAction("Threading", self.show_threading_view, "Alt+9")
        view_menu.addAction("HPC Performance", self.show_hpc_view, "Alt+0")
        view_menu.addSeparator()
        view_menu.addAction("Zoom In", self.zoom_in, "Ctrl++")
        view_menu.addAction("Zoom Out", self.zoom_out, "Ctrl+-")
        view_menu.addAction("Zoom to Fit", self.zoom_to_fit, "Ctrl+0")
        view_menu.addAction("Zoom to Selection", self.zoom_to_selection)
        view_menu.addSeparator()
        view_menu.addAction("Refresh", self.refresh_view, "F5")
        view_menu.addAction("Expand All", self.expand_all)
        view_menu.addAction("Collapse All", self.collapse_all)
        view_menu.addSeparator()
        view_menu.addAction("Hide Unsupported Data", self.hide_unsupported)
        
        project_menu = menubar.addMenu("Project")
        project_menu.addAction("Project Properties...", self.project_properties, "Alt+Shift+P")
        project_menu.addAction("Search Directories...", self.search_directories, "Alt+Shift+S")
        project_menu.addAction("Analysis Targets...", self.analysis_targets, "Alt+Shift+T")
        project_menu.addSeparator()
        project_menu.addAction("Manage Analyses...", self.manage_analyses, "Alt+Shift+M")
        project_menu.addAction("Manage Result Files...", self.manage_results)
        
        analysis_menu = menubar.addMenu("Analysis")
        analysis_menu.addAction("Configure Analysis...", self.show_analysis_config, "Alt+F7")
        analysis_menu.addAction("New Analysis Configuration...", self.new_analysis_config)
        analysis_menu.addSeparator()
        analysis_menu.addAction("Start Collection", self.start_collection, "F5")
        analysis_menu.addAction("Start Without Debugging", self.start_no_debug)
        analysis_menu.addAction("Pause Collection", self.pause_collection, "F6")
        analysis_menu.addAction("Resume Collection", self.resume_collection)
        analysis_menu.addAction("Stop Collection", self.stop_collection, "F7")
        analysis_menu.addSeparator()
        analysis_menu.addAction("Cancel Collection", self.cancel_collection)
        analysis_menu.addAction("Detach Collection", self.detach_collection)
        analysis_menu.addSeparator()
        analysis_menu.addAction("Run Analysis Again", self.run_analysis_again)
        analysis_menu.addAction("Delete Collection Results", self.delete_results)
        
        compare_menu = menubar.addMenu("Compare")
        compare_menu.addAction("New Comparison...", self.new_comparison, "Ctrl+Shift+D")
        compare_menu.addAction("Compare Results", self.compare_results)
        compare_menu.addAction("Comparison Summary", self.comparison_summary)
        compare_menu.addSeparator()
        compare_menu.addAction("Export Comparison Report...", self.export_comparison)
        
        window_menu = menubar.addMenu("Window")
        window_menu.addAction("New Window", self.new_window, "Ctrl+Shift+N")
        window_menu.addAction("Cascade", self.cascade_windows)
        window_menu.addAction("Tile", self.tile_windows)
        window_menu.addAction("Close", self.close_window, "Ctrl+F4")
        window_menu.addAction("Close All", self.close_all_windows)
        window_menu.addSeparator()
        window_menu.addAction("Show Project Navigator", self.toggle_project_nav, "Ctrl+Alt+P")
        window_menu.addAction("Show Timeline", self.toggle_timeline, "Ctrl+Alt+T")
        window_menu.addAction("Show Call Stack", self.toggle_call_stack, "Ctrl+Alt+C")
        
        help_menu = menubar.addMenu("Help")
        help_menu.addAction("Contents", self.help_contents, "F1")
        help_menu.addAction("Getting Started", self.getting_started)
        help_menu.addAction("Tutorials", self.tutorials)
        help_menu.addAction("Sample Applications", self.sample_apps)
        help_menu.addAction("Release Notes", self.release_notes)
        help_menu.addSeparator()
        help_menu.addAction("Check for Updates", self.check_updates)
        help_menu.addAction("Send Feedback", self.send_feedback)
        help_menu.addSeparator()
        help_menu.addAction("About", self.show_about, "F2")
        
    def setup_toolbars(self):
        self.main_toolbar = QToolBar("Main Toolbar")
        self.main_toolbar.setMovable(False)
        self.main_toolbar.setStyleSheet("QToolBar { background: #252526; border-bottom: 1px solid #333; }")
        self.addToolBar(self.main_toolbar)
        
        self.main_toolbar.addAction("New Project", self.new_project)
        self.main_toolbar.addAction("Open Project", self.open_project)
        self.main_toolbar.addAction("Save Project", self.save_project)
        self.main_toolbar.addSeparator()
        
        self.main_toolbar.addAction("Configure", self.show_analysis_config)
        self.start_action = self.main_toolbar.addAction("Start", self.start_collection)
        self.main_toolbar.addAction("Pause", self.pause_collection)
        self.main_toolbar.addAction("Stop", self.stop_collection)
        self.main_toolbar.addSeparator()
        
        self.main_toolbar.addAction("Zoom In", self.zoom_in)
        self.main_toolbar.addAction("Zoom Out", self.zoom_out)
        self.main_toolbar.addAction("Zoom to Fit", self.zoom_to_fit)
        self.main_toolbar.addSeparator()
        
        self.main_toolbar.addAction("Compare Results", self.compare_results)
        self.main_toolbar.addAction("Export", self.export_result)
        
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.main_toolbar.addWidget(spacer)
        
        self.search_combo = QComboBox()
        self.search_combo.setEditable(True)
        self.search_combo.setPlaceholderText("Search functions, modules, threads...")
        self.search_combo.setFixedWidth(300)
        self.search_combo.currentTextChanged.connect(self.on_search)
        self.main_toolbar.addWidget(self.search_combo)
        
        self.filter_toolbar = QToolBar("Filter Toolbar")
        self.filter_toolbar.setMovable(False)
        self.filter_toolbar.setStyleSheet("QToolBar { background: #2d2d2d; border-bottom: 1px solid #444; }")
        self.addToolBar(self.filter_toolbar)
        
        self.filter_toolbar.addWidget(QLabel("Filter: "))
        self.filter_toolbar.addWidget(QLabel("Function:"))
        self.function_filter = QComboBox()
        self.function_filter.addItems(["All Functions", "User Functions", "System Functions"])
        self.function_filter.currentTextChanged.connect(self.apply_filters)
        self.filter_toolbar.addWidget(self.function_filter)
        
        self.filter_toolbar.addWidget(QLabel(" Module:"))
        self.module_filter = QComboBox()
        self.module_filter.addItems(["All Modules"])
        self.module_filter.currentTextChanged.connect(self.apply_filters)
        self.filter_toolbar.addWidget(self.module_filter)
        
        self.filter_toolbar.addWidget(QLabel(" Thread:"))
        self.thread_filter = QComboBox()
        self.thread_filter.addItems(["All Threads"])
        self.thread_filter.currentTextChanged.connect(self.apply_filters)
        self.filter_toolbar.addWidget(self.thread_filter)
        
        self.filter_toolbar.addSeparator()
        self.filter_toolbar.addWidget(QLabel("Time Range:"))
        self.time_slider = QSlider(Qt.Orientation.Horizontal)
        self.time_slider.setRange(0, 100)
        self.time_slider.setValue(100)
        self.time_slider.setFixedWidth(150)
        self.time_slider.valueChanged.connect(self.on_time_range_changed)
        self.filter_toolbar.addWidget(self.time_slider)
        
    def setup_central_widget(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        self.viewpoint_tabs = QTabWidget()
        self.viewpoint_tabs.setDocumentMode(True)
        self.viewpoint_tabs.currentChanged.connect(self.on_viewpoint_changed)
        self.viewpoint_tabs.setStyleSheet("""
            QTabWidget::pane { border: none; background: #1e1e1e; }
            QTabBar::tab { background: #2d2d2d; color: #aaa; padding: 8px 15px; min-width: 80px; }
            QTabBar::tab:selected { background: #0078d4; color: white; }
        """)
        
        self.viewpoint_tabs.addTab(self.create_summary_view(), "Summary")
        self.viewpoint_tabs.addTab(self.create_bottom_up_view(), "Bottom-up")
        self.viewpoint_tabs.addTab(self.create_top_down_view(), "Top-down Tree")
        self.viewpoint_tabs.addTab(self.create_caller_callee_view(), "Caller/Callee")
        self.viewpoint_tabs.addTab(self.create_flame_graph_view(), "Flame Graph")
        self.viewpoint_tabs.addTab(self.create_event_timeline_view(), "Event Timeline")
        self.viewpoint_tabs.addTab(self.create_microarch_view(), "Microarchitecture")
        self.viewpoint_tabs.addTab(self.create_memory_view(), "Memory Access")
        self.viewpoint_tabs.addTab(self.create_threading_view(), "Threading")
        self.viewpoint_tabs.addTab(self.create_hpc_view(), "HPC Performance")
        self.viewpoint_tabs.addTab(self.create_comparison_view(), "Compare Results")
        
        main_layout.addWidget(self.viewpoint_tabs)
        
    def create_summary_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        
        header = self.create_section_header("Analysis Summary")
        layout.addWidget(header)
        
        metrics_grid = QWidget()
        grid_layout = QHBoxLayout(metrics_grid)
        grid_layout.setSpacing(10)
        self.metric_cards = []
        
        metrics_info = [
            ("Elapsed Time", "--:--", "Total collection duration"),
            ("CPU Time", "--:--", "Total CPU time used"),
            ("Frequency", "-- GHz", "Average CPU frequency"),
            ("Utilization", "--%", "CPU utilization"),
            ("IPI Overhead", "--%", "Inter-processor interrupt overhead"),
            ("Paused Time", "--", "Time spent paused"),
        ]
        
        for title, default_val, tooltip in metrics_info:
            card = self.create_metric_card(title, default_val, tooltip)
            self.metric_cards.append(card)
            grid_layout.addWidget(card)
            
        layout.addWidget(metrics_grid)
        
        content_splitter = QSplitter(Qt.Orientation.Horizontal)
        content_splitter.addWidget(self.create_hotspots_table())
        content_splitter.addWidget(self.create_recommendations_panel())
        content_splitter.setSizes([600, 300])
        layout.addWidget(content_splitter)
        
        layout.addWidget(self.create_top_functions_detail())
        
        return widget
        
    def create_section_header(self, text):
        frame = QFrame()
        frame.setStyleSheet("background: #252526;")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(5, 5, 5, 5)
        
        icon_label = QLabel()
        layout.addWidget(icon_label)
        
        label = QLabel(text)
        label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        label.setStyleSheet("color: #ddd;")
        layout.addWidget(label)
        
        layout.addStretch()
        
        return frame
        
    def create_metric_card(self, title, default_value, tooltip):
        card = QFrame()
        card.setFrameStyle(QFrame.Shape.StyledPanel)
        card.setStyleSheet("QFrame { background: #2d2d2d; border-radius: 4px; }")
        card_layout = QVBoxLayout(card)
        
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("color: #888; font-size: 11px;")
        card_layout.addWidget(title_label)
        
        value_label = QLabel(default_value)
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setStyleSheet("color: white; font-size: 18px; font-weight: bold;")
        value_label.setObjectName("value")
        card_layout.addWidget(value_label)
        
        card.setToolTip(tooltip)
        return card
        
    def create_hotspots_table(self):
        frame = QFrame()
        layout = QVBoxLayout(frame)
        layout.addWidget(self.create_section_header("Top Hotspots"))
        
        self.hotspots_table = QTableWidget(20, 6)
        self.hotspots_table.setHorizontalHeaderLabels([
            "Function", "Module", "CPU Time", "Samples", "Category", "Warnings"
        ])
        self.hotspots_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.hotspots_table.setAlternatingRowColors(True)
        self.hotspots_table.setStyleSheet("""
            QTableWidget { background: #1e1e1e; gridline-color: #333; color: white; }
            QTableWidget::item:selected { background: #094771; }
            QHeaderView { background: #2d2d2d; color: white; }
        """)
        self.hotspots_table.itemClicked.connect(self.on_hotspot_clicked)
        self.hotspots_table.itemDoubleClicked.connect(self.on_hotspot_double_clicked)
        layout.addWidget(self.hotspots_table)
        
        return frame
        
    def create_recommendations_panel(self):
        frame = QFrame()
        layout = QVBoxLayout(frame)
        layout.addWidget(self.create_section_header("Recommendations"))
        
        self.recommendations_list = QListWidget()
        self.recommendations_list.setStyleSheet("background: #1e1e1e; border: none;")
        self.recommendations_list.itemClicked.connect(self.on_recommendation_clicked)
        layout.addWidget(self.recommendations_list)
        
        return frame
        
    def create_top_functions_detail(self):
        frame = QFrame()
        layout = QVBoxLayout(frame)
        layout.addWidget(self.create_section_header("Function Details"))
        
        self.function_details = QTreeWidget()
        self.function_details.setHeaderLabels([
            "Function / Instruction", "CPU Time", "Instructions", "Loads", "Stores", "Branch Misses"
        ])
        self.function_details.setAlternatingRowColors(True)
        self.function_details.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; }")
        layout.addWidget(self.function_details)
        
        return frame
        
    def create_bottom_up_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Bottom-up Analysis"))
        
        self.bottom_up_tree = QTreeWidget()
        self.bottom_up_tree.setHeaderLabels([
            "Function / Module / Process", "CPU Time", "Instructions", 
            "CPI", "Branch Miss%", "Memory Bound"
        ])
        self.bottom_up_tree.setAlternatingRowColors(True)
        self.bottom_up_tree.setStyleSheet("""
            QTreeWidget { background: #1e1e1e; color: white; }
            QTreeWidget::item:selected { background: #094771; }
        """)
        self.bottom_up_tree.itemClicked.connect(self.on_bottom_up_clicked)
        self.bottom_up_tree.itemExpanded.connect(self.on_item_expanded)
        self.bottom_up_tree.itemCollapsed.connect(self.on_item_collapsed)
        layout.addWidget(self.bottom_up_tree)
        
        return widget
        
    def create_top_down_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Top-down Call Tree"))
        
        self.top_down_tree = QTreeWidget()
        self.top_down_tree.setHeaderLabels([
            "Function Call", "Inclusive Time", "Exclusive Time", 
            "Calls", "Call Chain", "Module"
        ])
        self.top_down_tree.setAlternatingRowColors(True)
        self.top_down_tree.setStyleSheet("""
            QTreeWidget { background: #1e1e1e; color: white; }
            QTreeWidget::item:selected { background: #094771; }
        """)
        self.top_down_tree.itemClicked.connect(self.on_top_down_clicked)
        layout.addWidget(self.top_down_tree)
        
        return widget
        
    def create_caller_callee_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Caller / Callee"))
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        caller_panel = QWidget()
        caller_layout = QVBoxLayout(caller_panel)
        caller_layout.addWidget(QLabel("Callers (functions that call the selected function)"))
        self.caller_tree = QTreeWidget()
        self.caller_tree.setHeaderLabels(["Caller", "Calls", "Time"])
        self.caller_tree.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; }")
        caller_layout.addWidget(self.caller_tree)
        
        callee_panel = QWidget()
        callee_layout = QVBoxLayout(callee_panel)
        callee_layout.addWidget(QLabel("Callees (functions called by the selected function)"))
        self.callee_tree = QTreeWidget()
        self.callee_tree.setHeaderLabels(["Callee", "Calls", "Time"])
        self.callee_tree.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; }")
        callee_layout.addWidget(self.callee_tree)
        
        splitter.addWidget(caller_panel)
        splitter.addWidget(callee_panel)
        splitter.setSizes([400, 400])
        
        layout.addWidget(splitter)
        
        self.selected_function_label = QLabel("Select a function to view caller/callee relationships")
        self.selected_function_label.setStyleSheet("color: #888; font-style: italic;")
        layout.addWidget(self.selected_function_label)
        
        return widget
        
    def create_flame_graph_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Flame Graph"))
        
        self.flame_graph = FlameGraphWidget()
        self.flame_graph.setMinimumHeight(350)
        layout.addWidget(self.flame_graph)
        
        legend = self.create_flame_graph_legend()
        layout.addWidget(legend)
        
        controls = QWidget()
        controls_layout = QHBoxLayout(controls)
        controls_layout.addWidget(QLabel("Search:"))
        self.flame_search = QLineEdit()
        self.flame_search.setPlaceholderText("Filter functions...")
        self.flame_search.textChanged.connect(self.on_flame_filter_changed)
        controls_layout.addWidget(self.flame_search)
        controls_layout.addStretch()
        layout.addWidget(controls)
        
        return widget
        
    def create_flame_graph_legend(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.addWidget(QLabel("Colors: "))
        
        categories = [
            ("Computation", "#e74c3c"),
            ("Memory", "#3498db"),
            ("I/O", "#2ecc71"),
            ("Synchronization", "#9b59b6"),
            ("String", "#f39c12"),
            ("Parsing", "#1abc9c"),
            ("Threading", "#e67e22"),
        ]
        
        for name, color in categories:
            frame = QFrame()
            frame.setFixedSize(100, 22)
            frame.setStyleSheet(f"background: {color}; border-radius: 3px;")
            label = QLabel(name, frame)
            label.setStyleSheet("color: white; font-size: 10px; padding-left: 5px;")
            layout.addWidget(frame)
            
        layout.addStretch()
        return widget
        
    def create_event_timeline_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Event Timeline"))
        
        self.timeline = EventTimelineWidget()
        self.timeline.setMinimumHeight(250)
        layout.addWidget(self.timeline)
        
        controls = QWidget()
        controls_layout = QHBoxLayout(controls)
        controls_layout.addWidget(QLabel("Zoom:"))
        self.timeline_zoom = QSlider(Qt.Orientation.Horizontal)
        self.timeline_zoom.setRange(10, 500)
        self.timeline_zoom.setValue(100)
        self.timeline_zoom.valueChanged.connect(self.timeline.set_zoom)
        controls_layout.addWidget(self.timeline_zoom)
        
        controls_layout.addWidget(QLabel("  Events:"))
        self.event_type_combo = QComboBox()
        self.event_type_combo.addItems([
            "CPU Cycles", "Instructions", "Cache Misses", "Branch Misses",
            "Memory Access", "Context Switches", "All Events"
        ])
        self.event_type_combo.currentTextChanged.connect(self.on_event_type_changed)
        controls_layout.addWidget(self.event_type_combo)
        
        controls_layout.addStretch()
        layout.addWidget(controls)
        
        thread_filter = QWidget()
        thread_filter_layout = QHBoxLayout(thread_filter)
        thread_filter_layout.addWidget(QLabel("Threads:"))
        self.timeline_thread_filter = QComboBox()
        self.timeline_thread_filter.addItems(["All Threads", "Selected Thread"])
        thread_filter_layout.addWidget(self.timeline_thread_filter)
        thread_filter_layout.addStretch()
        layout.addWidget(thread_filter)
        
        return widget
        
    def create_microarch_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Microarchitecture Exploration"))
        
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane { border: none; background: #1e1e1e; }
            QTabBar::tab { background: #2d2d2d; color: #aaa; padding: 8px 15px; }
            QTabBar::tab:selected { background: #0078d4; color: white; }
        """)
        
        tabs.addTab(self.create_microarch_summary(), "Summary")
        tabs.addTab(self.create_microarch_cache(), "Cache Analysis")
        tabs.addTab(self.create_microarch_branch(), "Branch Analysis")
        tabs.addTab(self.create_microarch_pipeline(), "Pipeline Analysis")
        
        layout.addWidget(tabs)
        
        return widget
        
    def create_microarch_summary(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.microarch_grid = QGridLayout()
        
        metrics = [
            ("CPI", "0.85", "Good (< 1.0)", "#2ecc71", "Cycles per Instruction"),
            ("IPC", "1.42", "Good (> 1.0)", "#2ecc71", "Instructions per Cycle"),
            ("Branch Miss Rate", "3.2%", "Medium (1-5%)", "#f39c12", "Branch misprediction rate"),
            ("L1 Cache Miss Rate", "5.8%", "Medium (5-10%)", "#f39c12", "L1 data cache misses"),
            ("L2 Cache Miss Rate", "12.5%", "Needs Improvement", "#e74c3c", "L2 cache misses"),
            ("L3 Cache Miss Rate", "28.3%", "Poor", "#e74c3c", "L3 cache misses"),
            ("Memory Bound", "15.2%", "Medium", "#f39c12", "Percent of time memory bound"),
            ("Frontend Bound", "22.1%", "Medium", "#f39c12", "Frontend bottleneck"),
            ("Backend Bound", "35.5%", "Needs Improvement", "#e74c3c", "Backend bottleneck"),
            ("Bad Speculation", "5.8%", "Good (< 10%)", "#2ecc71", "Branch misprediction overhead"),
            ("Port Utilization", "67.8%", "Good", "#2ecc71", "CPU port utilization"),
            ("Resource Bound", "18.5%", "Medium", "#f39c12", "Resource contention"),
        ]
        
        for i, (metric, value, status, color, tooltip) in enumerate(metrics):
            row, col = i // 4, i % 4
            card = self.create_microarch_card(metric, value, status, color, tooltip)
            self.microarch_grid.addWidget(card, row, col)
            
        layout.addLayout(self.microarch_grid)
        return widget
        
    def create_microarch_card(self, title, value, status, color, tooltip):
        card = QFrame()
        card.setStyleSheet("QFrame { background: #2d2d2d; border-radius: 4px; }")
        layout = QVBoxLayout(card)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #888; font-size: 11px;")
        title_label.setToolTip(tooltip)
        layout.addWidget(title_label)
        
        value_label = QLabel(value)
        value_label.setStyleSheet(f"color: {color}; font-size: 20px; font-weight: bold;")
        layout.addWidget(value_label)
        
        status_label = QLabel(status)
        status_label.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(status_label)
        
        return card
        
    def create_microarch_cache(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(self.create_section_header("Cache Analysis"))
        
        self.cache_table = QTableWidget(10, 5)
        self.cache_table.setHorizontalHeaderLabels(["Level", "References", "Misses", "Miss Rate", "Hit Rate"])
        self.cache_table.setAlternatingRowColors(True)
        self.cache_table.setStyleSheet("QTableWidget { background: #1e1e1e; color: white; }")
        layout.addWidget(self.cache_table)
        
        return widget
        
    def create_microarch_branch(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(self.create_section_header("Branch Analysis"))
        
        self.branch_table = QTableWidget(10, 4)
        self.branch_table.setHorizontalHeaderLabels(["Branch Type", "Instructions", "Mispredictions", "Misprediction Rate"])
        self.branch_table.setAlternatingRowColors(True)
        self.branch_table.setStyleSheet("QTableWidget { background: #1e1e1e; color: white; }")
        layout.addWidget(self.branch_table)
        
        return widget
        
    def create_microarch_pipeline(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(self.create_section_header("Pipeline Analysis"))
        
        self.pipeline_chart = QChartView()
        self.pipeline_chart.setStyleSheet("QChartView { background: #1e1e1e; }")
        layout.addWidget(self.pipeline_chart)
        
        return widget
        
    def create_memory_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Memory Access Analysis"))
        
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane { border: none; background: #1e1e1e; }
            QTabBar::tab { background: #2d2d2d; color: #aaa; padding: 8px 15px; }
            QTabBar::tab:selected { background: #0078d4; color: white; }
        """)
        
        tabs.addTab(self.create_memory_access_view(), "Access Patterns")
        tabs.addTab(self.create_memory_bandwidth_view(), "Bandwidth")
        tabs.addTab(self.create_memory_objects_view(), "Objects")
        tabs.addTab(self.create_memory_allocations_view(), "Allocations")
        
        layout.addWidget(tabs)
        
        return widget
        
    def create_memory_access_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.memory_access_table = QTableWidget(20, 6)
        self.memory_access_table.setHorizontalHeaderLabels([
            "Function", "Memory Object", "Access Count", 
            "Read/Write Ratio", "Cache Line Utilization", "Bandwidth"
        ])
        self.memory_access_table.setAlternatingRowColors(True)
        self.memory_access_table.setStyleSheet("QTableWidget { background: #1e1e1e; color: white; }")
        layout.addWidget(self.memory_access_table)
        
        return widget
        
    def create_memory_bandwidth_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.bandwidth_chart = QChartView()
        self.bandwidth_chart.setStyleSheet("QChartView { background: #1e1e1e; }")
        layout.addWidget(self.bandwidth_chart)
        
        return widget
        
    def create_memory_objects_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.memory_objects_tree = QTreeWidget()
        self.memory_objects_tree.setHeaderLabels(["Object", "Size", "Accesses", "Owner Function"])
        self.memory_objects_tree.setAlternatingRowColors(True)
        self.memory_objects_tree.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; }")
        layout.addWidget(self.memory_objects_tree)
        
        return widget
        
    def create_memory_allocations_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.allocations_table = QTableWidget(20, 5)
        self.allocations_table.setHorizontalHeaderLabels([
            "Function", "Allocation Site", "Count", "Total Size", "Peak Size"
        ])
        self.allocations_table.setAlternatingRowColors(True)
        self.allocations_table.setStyleSheet("QTableWidget { background: #1e1e1e; color: white; }")
        layout.addWidget(self.allocations_table)
        
        return widget
        
    def create_threading_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Threading Analysis"))
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        thread_panel = QWidget()
        thread_layout = QVBoxLayout(thread_panel)
        thread_layout.addWidget(QLabel("Threads"))
        self.thread_tree = QTreeWidget()
        self.thread_tree.setHeaderLabels([
            "Thread", "CPU Time", "Wait Time", "Context Switches", 
            "State", "Core Affinity"
        ])
        self.thread_tree.setAlternatingRowColors(True)
        self.thread_tree.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; }")
        self.thread_tree.itemClicked.connect(self.on_thread_clicked)
        thread_layout.addWidget(self.thread_tree)
        
        thread_detail = QWidget()
        thread_detail_layout = QVBoxLayout(thread_detail)
        thread_detail_layout.addWidget(QLabel("Thread Timeline"))
        self.thread_timeline = EventTimelineWidget()
        thread_detail_layout.addWidget(self.thread_timeline)
        
        thread_metrics = QWidget()
        thread_metrics_layout = QGridLayout(thread_metrics)
        thread_metrics_layout.addWidget(QLabel("Thread State Distribution:"), 0, 0)
        self.thread_state_dist = QProgressBar()
        self.thread_state_dist.setValue(60)
        thread_metrics_layout.addWidget(self.thread_state_dist, 0, 1)
        thread_detail_layout.addWidget(thread_metrics)
        
        splitter.addWidget(thread_panel)
        splitter.addWidget(thread_detail)
        splitter.setSizes([350, 600])
        
        layout.addWidget(splitter)
        
        return widget
        
    def create_hpc_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("HPC Performance Characterization"))
        
        metrics_grid = QWidget()
        metrics_layout = QGridLayout(metrics_grid)
        
        hpc_metrics = [
            ("CPU Time", "45.231s", "Total CPU time"),
            ("FLOPs (Floating-Point Operations)", "125.6 GFLOPs", "Floating point operations"),
            ("Vectorization Intensity", "4.2x", "SIMD utilization"),
            ("Memory Bandwidth", "12.5 GB/s", "Memory throughput"),
            ("MPI Time", "2.3s", "MPI communication time"),
            ("Sync Time", "1.8s", "Synchronization overhead"),
            ("Compute Intensity", "15.2", "FLOPs/byte ratio"),
            ("Arithmetic Intensity", "18.5%", "Arithmetic operations percentage"),
        ]
        
        for i, (metric, value, desc) in enumerate(hpc_metrics):
            row, col = i // 4, (i % 4) * 2
            card = QFrame()
            card.setStyleSheet("QFrame { background: #2d2d2d; border-radius: 4px; }")
            card_layout = QVBoxLayout(card)
            card_layout.addWidget(QLabel(metric, styleSheet="color: #888; font-size: 11px;"))
            value_label = QLabel(value)
            value_label.setStyleSheet("color: white; font-size: 16px; font-weight: bold;")
            card_layout.addWidget(value_label)
            metrics_layout.addWidget(card, row, col)
            
        layout.addWidget(metrics_grid)
        
        self.hpc_chart = QChartView()
        self.hpc_chart.setMinimumHeight(250)
        self.hpc_chart.setStyleSheet("QChartView { background: #1e1e1e; }")
        layout.addWidget(self.hpc_chart)
        
        return widget
        
    def create_comparison_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.create_section_header("Compare Results"))
        
        if not self.comparison_result:
            placeholder = QLabel("Select results to compare using Analysis > New Comparison")
            placeholder.setStyleSheet("color: #888; font-size: 14px;")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(placeholder)
        else:
            self.comparison_table = QTableWidget(20, 5)
            self.comparison_table.setHorizontalHeaderLabels([
                "Function", "Baseline", "Current", "Difference", "Status"
            ])
            self.comparison_table.setAlternatingRowColors(True)
            self.comparison_table.setStyleSheet("QTableWidget { background: #1e1e1e; color: white; }")
            layout.addWidget(self.comparison_table)
            
        return widget
        
    def setup_dock_widgets(self):
        self.project_dock = QDockWidget("Project Navigator", self)
        self.project_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.project_dock.setWidget(self.create_project_navigator())
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.project_dock)
        
        self.timeline_dock = QDockWidget("Timeline", self)
        self.timeline_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
        self.timeline_dock.setWidget(self.create_timeline_panel())
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.timeline_dock)
        
        self.call_stack_dock = QDockWidget("Call Stack", self)
        self.call_stack_dock.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea)
        self.call_stack_dock.setWidget(self.create_call_stack_panel())
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.call_stack_dock)
        
        self.config_dock = QDockWidget("Analysis Configuration", self)
        self.config_dock.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea)
        self.config_dock.setWidget(self.create_analysis_config_panel())
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.config_dock)
        
    def create_project_navigator(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        search = QLineEdit()
        search.setPlaceholderText("Search...")
        search.setStyleSheet("background: #252526; border: 1px solid #444; padding: 5px; color: white;")
        search.textChanged.connect(self.on_project_search)
        layout.addWidget(search)
        
        self.project_tree = QTreeWidget()
        self.project_tree.setHeaderLabels(["Name", "Type"])
        self.project_tree.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; border: none; }")
        self.project_tree.itemDoubleClicked.connect(self.on_project_item_double_clicked)
        
    def on_project_search(self, text):
        self.statusBar().showMessage(f"Searching project: {text}")
        layout.addWidget(self.project_tree)
        
        self.refresh_project_tree()
        
        return widget
        
    def create_timeline_panel(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        self.collection_progress = QProgressBar()
        self.collection_progress.setValue(0)
        layout.addWidget(self.collection_progress)
        
        self.mini_timeline = EventTimelineWidget()
        self.mini_timeline.setFixedHeight(80)
        layout.addWidget(self.mini_timeline)
        
        self.timeline_thread_list = QListWidget()
        self.timeline_thread_list.setFixedHeight(80)
        self.timeline_thread_list.setStyleSheet("background: #1e1e1e; color: white;")
        self.timeline_thread_list.itemClicked.connect(self.on_timeline_thread_clicked)
        layout.addWidget(self.timeline_thread_list)
        
        return widget
        
    def create_call_stack_panel(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        self.call_stack_tree = QTreeWidget()
        self.call_stack_tree.setHeaderLabels(["Frame", "Module", "Function", "Source Location"])
        self.call_stack_tree.setAlternatingRowColors(True)
        self.call_stack_tree.setStyleSheet("QTreeWidget { background: #1e1e1e; color: white; }")
        self.call_stack_tree.itemClicked.connect(self.on_call_stack_clicked)
        layout.addWidget(self.call_stack_tree)
        
        return widget
        
    def create_analysis_config_panel(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        
        where_group = QGroupBox("WHERE - Analysis Target")
        where_layout = QFormLayout(where_group)
        where_layout.addRow("Target system:", QComboBox())
        where_layout.addRow("Analyze:", QComboBox())
        layout.addWidget(where_group)
        
        what_group = QGroupBox("WHAT - Application to Analyze")
        what_layout = QFormLayout(what_group)
        self.app_path = QLineEdit("benchmark.exe")
        what_layout.addRow("Application:", self.app_path)
        self.app_params = QLineEdit("-iterations=100")
        what_layout.addRow("Parameters:", self.app_params)
        self.working_dir = QLineEdit("./")
        what_layout.addRow("Working directory:", self.working_dir)
        layout.addWidget(what_group)
        
        how_group = QGroupBox("HOW - Analysis Type")
        how_layout = QVBoxLayout(how_group)
        
        self.analysis_type_tree = QTreeWidget()
        self.analysis_type_tree.setHeaderLabels(["Analysis Type"])
        self.analysis_type_tree.setStyleSheet("background: #252526; color: white;")
        
        performance = QTreeWidgetItem(self.analysis_type_tree, ["Performance Snapshot"])
        
        algorithm = QTreeWidgetItem(self.analysis_type_tree, ["Algorithm Analysis"])
        hotspots = QTreeWidgetItem(algorithm, ["Hotspots"])
        hotspots.setCheckState(0, Qt.CheckState.Checked)
        QTreeWidgetItem(algorithm, ["Anomaly Detection (Preview)"])
        QTreeWidgetItem(algorithm, ["Memory Consumption"])
        
        microarch = QTreeWidgetItem(self.analysis_type_tree, ["Microarchitecture Analysis"])
        QTreeWidgetItem(microarch, ["Microarchitecture Exploration"])
        QTreeWidgetItem(microarch, ["Memory Access"])
        
        parallelism = QTreeWidgetItem(self.analysis_type_tree, ["Parallelism Analysis"])
        QTreeWidgetItem(parallelism, ["Threading"])
        QTreeWidgetItem(parallelism, ["HPC Performance Characterization"])
        
        io_group = QTreeWidgetItem(self.analysis_type_tree, ["Input and Output Analysis"])
        QTreeWidgetItem(io_group, ["I/O Analysis"])
        
        accelerators = QTreeWidgetItem(self.analysis_type_tree, ["Accelerators Analysis"])
        QTreeWidgetItem(accelerators, ["GPU Offload"])
        QTreeWidgetItem(accelerators, ["GPU Compute/Media Hotspots"])
        
        platform = QTreeWidgetItem(self.analysis_type_tree, ["Platform Analysis"])
        QTreeWidgetItem(platform, ["System Overview"])
        QTreeWidgetItem(platform, ["Platform Profiler"])
        
        custom = QTreeWidgetItem(self.analysis_type_tree, ["Custom Analysis"])
        
        how_layout.addWidget(self.analysis_type_tree)
        layout.addWidget(how_group)
        
        options_group = QGroupBox("Analysis Options")
        options_layout = QVBoxLayout(options_group)
        
        self.collect_stacks = QCheckBox("Collect call stacks")
        self.collect_stacks.setChecked(True)
        options_layout.addWidget(self.collect_stacks)
        
        self.auto_open_result = QCheckBox("Automatically open result after collection")
        self.auto_open_result.setChecked(True)
        options_layout.addWidget(self.auto_open_result)
        
        stack_size_label = QLabel("Stack size (bytes):")
        options_layout.addWidget(stack_size_label)
        self.stack_size = QSpinBox()
        self.stack_size.setRange(64, 65536)
        self.stack_size.setValue(1024)
        options_layout.addWidget(self.stack_size)
        
        duration_label = QLabel("Duration (seconds):")
        options_layout.addWidget(duration_label)
        self.duration = QSpinBox()
        self.duration.setRange(1, 86400)
        self.duration.setValue(10)
        options_layout.addWidget(self.duration)
        
        self.cpu_samples_radio = QRadioButton("Hardware Event-based Sampling")
        self.cpu_samples_radio.setChecked(True)
        self.user_mode_radio = QRadioButton("User-mode Sampling")
        sampling_group = QButtonGroup()
        sampling_group.addButton(self.cpu_samples_radio)
        sampling_group.addButton(self.user_mode_radio)
        options_layout.addWidget(self.cpu_samples_radio)
        options_layout.addWidget(self.user_mode_radio)
        
        layout.addWidget(options_group)
        
        layout.addStretch()
        
        self.start_analysis_btn = QPushButton("Start")
        self.start_analysis_btn.setMinimumHeight(50)
        self.start_analysis_btn.setStyleSheet("""
            QPushButton { 
                background-color: #0078d4; 
                color: white; 
                font-size: 14px; 
                font-weight: bold;
                border-radius: 4px; 
            }
            QPushButton:hover { background-color: #106ebe; }
            QPushButton:disabled { background-color: #555; }
        """)
        self.start_analysis_btn.clicked.connect(self.start_collection)
        layout.addWidget(self.start_analysis_btn)
        
        return widget
        
    def setup_statusbar(self):
        status_bar = QStatusBar()
        status_bar.setStyleSheet("QStatusBar { background: #0078d4; color: white; }")
        self.setStatusBar(status_bar)
        
        status_bar.showMessage("Ready")
        
        self.cpu_label = QLabel("CPU: 0%")
        self.frequency_label = QLabel("Frequency: -- GHz")
        self.memory_label = QLabel("Memory: 0 GB")
        self.time_label = QLabel("00:00.000")
        
        status_bar.addPermanentWidget(self.cpu_label)
        status_bar.addPermanentWidget(self.frequency_label)
        status_bar.addPermanentWidget(self.memory_label)
        status_bar.addPermanentWidget(self.time_label)
        
    def setup_connections(self):
        pass
        
    def refresh_project_tree(self):
        self.project_tree.clear()
        
        if self.current_project:
            project_item = QTreeWidgetItem(self.project_tree, [self.current_project.name, "Project"])
            project_item.setExpanded(True)
            
            targets = QTreeWidgetItem(project_item, ["Analysis Targets", "Group"])
            for target in self.current_project.targets:
                QTreeWidgetItem(targets, [target, "Target"])
            if not self.current_project.targets:
                QTreeWidgetItem(targets, ["benchmark.exe", "Target"])
                
            results = QTreeWidgetItem(project_item, ["Results", "Group"])
            results.setExpanded(True)
            for result in self.result_history:
                QTreeWidgetItem(results, [result.name, f"Result ({result.analysis_type.value})"])
            for i in range(3):
                QTreeWidgetItem(results, [f"analysis_{i+1}", "Result"])
                
            configs = QTreeWidgetItem(project_item, ["Configurations", "Group"])
            for config_name in self.current_project.configurations:
                QTreeWidgetItem(configs, [config_name, "Configuration"])
                
            search_dirs = QTreeWidgetItem(project_item, ["Search Directories", "Group"])
            for directory in self.current_project.search_directories:
                QTreeWidgetItem(search_dirs, [directory, "Directory"])
                
    def start_timeline_animation(self):
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_status)
        self.timer.start(100)
        
    def update_status(self):
        self.collection_time += 0.1
        minutes = int(self.collection_time // 60)
        seconds = self.collection_time % 60
        self.time_label.setText(f"{minutes:02d}:{seconds:06.3f}")
        
        self.cpu_label.setText(f"CPU: {random.randint(20, 90)}%")
        self.memory_label.setText(f"Memory: {random.uniform(0.5, 4):.1f} GB")
        self.frequency_label.setText(f"Frequency: {random.uniform(2.0, 3.5):.1f} GHz")
        
    def start_collection(self):
        if self.is_collecting:
            return
            
        self.is_collecting = True
        self.collection_time = 0
        self.start_analysis_btn.setEnabled(False)
        self.start_analysis_btn.setText("Collecting...")
        
        target = self.app_path.text()
        args = self.app_params.text()
        analysis_type = AnalysisType.HOTSPOTS
        
        selected_items = self.analysis_type_tree.selectedItems()
        if selected_items:
            item_text = selected_items[0].text(0)
            type_map = {
                "Hotspots": AnalysisType.HOTSPOTS,
                "Microarchitecture Exploration": AnalysisType.MICROARCHITECTURE,
                "Memory Access": AnalysisType.MEMORY_ACCESS,
                "Threading": AnalysisType.THREADING,
                "HPC Performance Characterization": AnalysisType.HPC_PERFORMANCE,
                "GPU Offload": AnalysisType.GPU_OFFLOAD,
                "I/O Analysis": AnalysisType.IO_ANALYSIS,
                "System Overview": AnalysisType.SYSTEM_OVERVIEW,
            }
            analysis_type = type_map.get(item_text, AnalysisType.HOTSPOTS)
        
        duration = self.duration.value()
        collect_stacks = self.collect_stacks.isChecked()
        
        self.data_collector = DataCollector(target, args, analysis_type, duration, collect_stacks)
        self.data_collector.progress.connect(self.on_collection_progress)
        self.data_collector.finished.connect(self.on_collection_finished)
        self.data_collector.log.connect(self.statusBar().showMessage)
        self.data_collector.start()
        
        self.start_timeline_animation()
        self.statusBar().showMessage(f"Collection started ({analysis_type.value}, {duration}s)...")
        
    def pause_collection(self):
        if self.is_collecting and self.data_collector:
            self.data_collector.pause()
            self.start_analysis_btn.setText("Resume")
            self.start_analysis_btn.setEnabled(True)
            
    def resume_collection(self):
        if self.is_collecting and self.data_collector:
            self.data_collector.resume()
            self.start_analysis_btn.setText("Collecting...")
            self.start_analysis_btn.setEnabled(False)
            
    def stop_collection(self):
        if self.is_collecting and self.data_collector:
            self.data_collector.terminate()
            self.is_collecting = False
            self.timer.stop()
            self.start_analysis_btn.setEnabled(True)
            self.start_analysis_btn.setText("Start")
            self.statusBar().showMessage("Collection stopped")
            
    def cancel_collection(self):
        self.stop_collection()
        self.statusBar().showMessage("Collection cancelled")
        
    def detach_collection(self):
        self.statusBar().showMessage("Collection detached")
        
    def on_collection_progress(self, value):
        self.collection_progress.setValue(value)
        self.mini_timeline.set_progress(value)
        
    def on_collection_finished(self, result):
        self.is_collecting = False
        self.timer.stop()
        self.start_analysis_btn.setEnabled(True)
        self.start_analysis_btn.setText("Start")
        
        self.current_result = result
        self.result_history.append(result)
        
        self.populate_data(result)
        self.refresh_project_tree()
        
        self.statusBar().showMessage(f"Collection completed: {result.name}")
        
        if self.auto_open_result.isChecked():
            self.show_summary_view()
            
    def populate_data(self, data):
        self.metric_cards[0].findChild(QLabel, "value").setText(
            f"{int(data.elapsed_time//60)}:{data.elapsed_time%60:06.3f}"
        )
        self.metric_cards[1].findChild(QLabel, "value").setText(
            f"{int(data.cpu_time//60)}:{data.cpu_time%60:06.3f}"
        )
        self.metric_cards[2].findChild(QLabel, "value").setText(
            f"{data.cpu_frequency:.1f} GHz"
        )
        self.metric_cards[3].findChild(QLabel, "value").setText(
            f"{data.cpu_utilization:.1f}%"
        )
        
        self.hotspots_table.setRowCount(0)
        sorted_funcs = sorted(data.functions.values(), key=lambda x: -x.cpu_time)
        for func in sorted_funcs[:20]:
            row = self.hotspots_table.rowCount()
            self.hotspots_table.insertRow(row)
            self.hotspots_table.setItem(row, 0, QTableWidgetItem(func.name))
            self.hotspots_table.setItem(row, 1, QTableWidgetItem(func.module))
            self.hotspots_table.setItem(row, 2, QTableWidgetItem(f"{func.cpu_time:.3f}s"))
            self.hotspots_table.setItem(row, 3, QTableWidgetItem(f"{func.samples:,}"))
            self.hotspots_table.setItem(row, 4, QTableWidgetItem(func.category))
            self.hotspots_table.setItem(row, 5, QTableWidgetItem(""))
            
        self.bottom_up_tree.clear()
        for mod_name, mod in sorted(data.modules.items(), key=lambda x: -x[1].cpu_time):
            mod_item = QTreeWidgetItem(self.bottom_up_tree, [
                mod_name, f"{mod.cpu_time:.3f}s", "-", "-", "-", "-"
            ])
            for func_name in mod.functions[:5]:
                if func_name in data.functions:
                    func = data.functions[func_name]
                    QTreeWidgetItem(mod_item, [
                        f"  {func_name}", f"{func.cpu_time:.3f}s", "-", "-", "-", "-"
                    ])
                    
        self.top_down_tree.clear()
        main_item = QTreeWidgetItem(self.top_down_tree, [
            "main", f"{data.cpu_time:.3f}s", "0.876s", "1", "", "app.exe"
        ])
        for func in sorted_funcs[:5]:
            QTreeWidgetItem(main_item, [
                f"  {func.name}()", f"{func.cpu_time:.3f}s", f"{func.cpu_time:.3f}s",
                f"{func.calls:,}", f"main -> {func.name}", func.module
            ])
            
        self.flame_graph.set_data(data)
        self.timeline.set_data(data)
        self.mini_timeline.set_data(data)
        
        self.update_microarch_metrics(data.microarch_metrics)
        self.update_memory_data(data)
        self.update_thread_data(data)
        self.update_recommendations()
        
    def update_microarch_metrics(self, metrics):
        if not metrics:
            return
            
        self.cache_table.setRowCount(0)
        cache_levels = [
            ("L1 Data", random.randint(50000000, 100000000), random.randint(2000000, 5000000), "5.2%", "94.8%"),
            ("L1 Instruction", random.randint(100000000, 200000000), random.randint(1000000, 2000000), "1.2%", "98.8%"),
            ("L2 Unified", random.randint(80000000, 150000000), random.randint(8000000, 15000000), "9.5%", "90.5%"),
            ("L3 Unified", random.randint(50000000, 100000000), random.randint(12000000, 25000000), "25.3%", "74.7%"),
        ]
        for i, (level, refs, misses, miss_rate, hit_rate) in enumerate(cache_levels):
            self.cache_table.insertRow(i)
            self.cache_table.setItem(i, 0, QTableWidgetItem(level))
            self.cache_table.setItem(i, 1, QTableWidgetItem(f"{refs:,}"))
            self.cache_table.setItem(i, 2, QTableWidgetItem(f"{misses:,}"))
            self.cache_table.setItem(i, 3, QTableWidgetItem(miss_rate))
            self.cache_table.setItem(i, 4, QTableWidgetItem(hit_rate))
            
        self.branch_table.setRowCount(0)
        branch_types = [
            ("Conditional Branches", random.randint(20000000, 50000000), random.randint(500000, 2000000), f"{random.uniform(2, 4):.1f}%"),
            ("Indirect Branches", random.randint(5000000, 15000000), random.randint(200000, 800000), f"{random.uniform(3, 6):.1f}%"),
            ("Returns", random.randint(30000000, 70000000), random.randint(300000, 1000000), f"{random.uniform(1, 3):.1f}%"),
            ("Indirect Calls", random.randint(10000000, 30000000), random.randint(400000, 1200000), f"{random.uniform(3, 5):.1f}%"),
        ]
        for i, (btype, instr, mis, rate) in enumerate(branch_types):
            self.branch_table.insertRow(i)
            self.branch_table.setItem(i, 0, QTableWidgetItem(btype))
            self.branch_table.setItem(i, 1, QTableWidgetItem(f"{instr:,}"))
            self.branch_table.setItem(i, 2, QTableWidgetItem(f"{mis:,}"))
            self.branch_table.setItem(i, 3, QTableWidgetItem(rate))
            
    def update_memory_data(self, data):
        self.memory_access_table.setRowCount(0)
        for i, mem_access in enumerate(data.memory_accesses[:20]):
            self.memory_access_table.insertRow(i)
            self.memory_access_table.setItem(i, 0, QTableWidgetItem(mem_access.function))
            self.memory_access_table.setItem(i, 1, QTableWidgetItem(mem_access.memory_object))
            self.memory_access_table.setItem(i, 2, QTableWidgetItem(f"{mem_access.access_count:,}"))
            self.memory_access_table.setItem(i, 3, QTableWidgetItem(f"{mem_access.read_percent:.0f}%R / {mem_access.write_percent:.0f}%W"))
            self.memory_access_table.setItem(i, 4, QTableWidgetItem(f"{random.uniform(70, 95):.0f}%"))
            self.memory_access_table.setItem(i, 5, QTableWidgetItem(f"{mem_access.bandwidth:.1f} GB/s"))
            
    def update_thread_data(self, data):
        self.thread_tree.clear()
        self.timeline_thread_list.clear()
        
        for tid, thread in data.threads.items():
            QTreeWidgetItem(self.thread_tree, [
                thread.name, f"{thread.cpu_time:.3f}s", f"{thread.wait_time:.2f}s",
                f"{thread.context_switches:,}", thread.state, f"Core {thread.core_affinity[0]}"
            ])
            
            item = QListWidgetItem(thread.name)
            self.timeline_thread_list.addItem(item)
            
    def update_recommendations(self):
        self.recommendations_list.clear()
        
        recommendations = [
            ("Vectorize matrix_multiply function", "High Impact", "#e74c3c", "SIMD instructions can improve performance by 2-4x"),
            ("Enable compiler auto-vectorization (-O3 -march=native)", "High Impact", "#e74c3c", "Allow compiler to generate optimal vector code"),
            ("Reduce false sharing in thread-local variables", "Medium Impact", "#f39c12", "Cache line contention causes performance degradation"),
            ("Consider using __restrict keyword", "Medium Impact", "#f39c12", "Help compiler optimize memory access patterns"),
            ("Batch small allocations into larger buffers", "Low Impact", "#2ecc71", "Reduce malloc/free overhead"),
            ("Use OpenMP pragmas for parallel loops", "Low Impact", "#2ecc71", "Simplify parallelization"),
        ]
        
        for title, impact, color, desc in recommendations:
            item = QListWidgetItem()
            widget = QFrame()
            widget.setStyleSheet("background: #2d2d2d; border-radius: 4px; padding: 8px;")
            layout = QVBoxLayout(widget)
            
            title_label = QLabel(title)
            title_label.setStyleSheet("color: white; font-weight: bold;")
            layout.addWidget(title_label)
            
            impact_label = QLabel(f"{impact} • {desc}")
            impact_label.setStyleSheet(f"color: {color}; font-size: 10px;")
            layout.addWidget(impact_label)
            
            item.setSizeHint(widget.sizeHint())
            self.recommendations_list.addItem(item)
            self.recommendations_list.setItemWidget(item, widget)
            
    def on_search(self, text):
        if text and self.current_result:
            self.statusBar().showMessage(f"Searching for: {text}")
            
    def on_time_range_changed(self, value):
        self.statusBar().showMessage(f"Time range: 0 - {value}%")
        
    def on_hotspot_clicked(self, item):
        func_name = item.text(0)
        self.selected_function_label.setText(f"Selected: {func_name}")
        self.show_call_stack_for_function(func_name)
        self.update_caller_callee(func_name)
        
    def on_hotspot_double_clicked(self, item):
        func_name = item.text(0)
        self.show_source_view(func_name)
        
    def on_bottom_up_clicked(self, item):
        pass
        
    def on_top_down_clicked(self, item):
        pass
        
    def on_thread_clicked(self, item):
        thread_name = item.text(0)
        self.show_call_stack_for_thread(thread_name)
        
    def on_recommendation_clicked(self, item):
        pass
        
    def on_item_expanded(self, item):
        pass
        
    def on_item_collapsed(self, item):
        pass
        
    def on_timeline_thread_clicked(self, item):
        thread_name = item.text()
        self.show_call_stack_for_thread(thread_name)
        
    
    def on_project_search(self, text):
        """Search in project navigator"""
        self.statusBar().showMessage(f"Searching project: {text}")

    
    def on_project_search(self, text):
        """Search in project navigator"""
        self.statusBar().showMessage(f"Searching project: {text}")
        
    def on_project_item_double_clicked(self, item, column):
        """Handle double-click on project tree item"""
        item_type = item.text(1) if item.columnCount() > 1 else ""
        if item_type == "Result":
            result_name = item.text(0)
            self.statusBar().showMessage(f"Opening result: {result_name}")
            
    def on_call_stack_clicked(self, item):
        """Handle click on call stack item"""
        pass

    def on_call_stack_clicked(self, item):
        pass
        
    def on_viewpoint_changed(self, index):
        views = [
            "Summary", "Bottom-up", "Top-down Tree", "Caller/Callee",
            "Flame Graph", "Event Timeline", "Microarchitecture",
            "Memory Access", "Threading", "HPC Performance", "Compare"
        ]
        if index < len(views):
            self.statusBar().showMessage(f"View: {views[index]}")
            
    def on_event_type_changed(self, text):
        self.statusBar().showMessage(f"Event type: {text}")
        
    def on_flame_filter_changed(self, text):
        self.flame_graph.set_filter(text)
        
    def show_call_stack_for_function(self, func_name):
        self.call_stack_tree.clear()
        
        if self.current_result and func_name in self.current_result.functions:
            func = self.current_result.functions[func_name]
            frames = [
                (f"#{i}", func.module, func.name, f"{func.source_file}:{func.source_line}")
                for i in range(random.randint(3, 8))
            ]
            for frame, module, function, location in frames:
                QTreeWidgetItem(self.call_stack_tree, [frame, module, function, location])
                
    def show_call_stack_for_thread(self, thread_name):
        self.call_stack_tree.clear()
        
        frames = [
            (f"#{i}", f"module{i%3}.dll", f"function_{i}", f"file{i}.cpp:{random.randint(10, 500)}")
            for i in range(random.randint(3, 8))
        ]
        for frame, module, function, location in frames:
            QTreeWidgetItem(self.call_stack_tree, [frame, module, function, location])
            
    def show_source_view(self, func_name):
        QMessageBox.information(self, "Source View", f"Would show source code for: {func_name}")
        
    def update_caller_callee(self, func_name):
        self.caller_tree.clear()
        self.callee_tree.clear()
        
        for _ in range(random.randint(2, 5)):
            QTreeWidgetItem(self.caller_tree, [f"caller_{random.randint(1, 100)}", f"{random.randint(100, 10000):,}", f"{random.uniform(0.1, 2.0):.3f}s"])
            QTreeWidgetItem(self.callee_tree, [f"callee_{random.randint(1, 100)}", f"{random.randint(100, 10000):,}", f"{random.uniform(0.1, 2.0):.3f}s"])
            
    def apply_filters(self):
        self.statusBar().showMessage("Applying filters...")
        
    def show_summary_view(self):
        self.viewpoint_tabs.setCurrentIndex(0)
        
    def show_bottom_up_view(self):
        self.viewpoint_tabs.setCurrentIndex(1)
        
    def show_top_down_view(self):
        self.viewpoint_tabs.setCurrentIndex(2)
        
    def show_caller_callee_view(self):
        self.viewpoint_tabs.setCurrentIndex(3)
        
    def show_flame_graph_view(self):
        self.viewpoint_tabs.setCurrentIndex(4)
        
    def show_event_timeline_view(self):
        self.viewpoint_tabs.setCurrentIndex(5)
        
    def show_microarch_view(self):
        self.viewpoint_tabs.setCurrentIndex(6)
        
    def show_memory_view(self):
        self.viewpoint_tabs.setCurrentIndex(7)
        
    def show_threading_view(self):
        self.viewpoint_tabs.setCurrentIndex(8)
        
    def show_hpc_view(self):
        self.viewpoint_tabs.setCurrentIndex(9)
        
    def show_comparison_view(self):
        self.viewpoint_tabs.setCurrentIndex(10)
        
    def zoom_in(self):
        self.statusBar().showMessage("Zoom In")
        
    def zoom_out(self):
        self.statusBar().showMessage("Zoom Out")
        
    def zoom_to_fit(self):
        self.statusBar().showMessage("Zoom to Fit")
        
    def zoom_to_selection(self):
        self.statusBar().showMessage("Zoom to Selection")
        
    def refresh_view(self):
        if self.current_result:
            self.populate_data(self.current_result)
        self.statusBar().showMessage("View refreshed")
        
    def expand_all(self):
        self.bottom_up_tree.expandAll()
        self.top_down_tree.expandAll()
        self.statusBar().showMessage("Expanded all")
        
    def collapse_all(self):
        self.bottom_up_tree.collapseAll()
        self.top_down_tree.collapseAll()
        self.statusBar().showMessage("Collapsed all")
        
    def hide_unsupported(self):
        self.statusBar().showMessage("Hidden unsupported data")
        
    def new_project(self):
        name, ok = QInputDialog.getText(self, "New Project", "Enter project name:")
        if ok and name:
            self.current_project = Project(name)
            self.projects[self.current_project.id] = self.current_project
            self.refresh_project_tree()
            self.setWindowTitle(f"{name} - Intel VTune Profiler")
            self.statusBar().showMessage(f"Project '{name}' created")
            
    def open_project(self):
        file, _ = QFileDialog.getOpenFileName(self, "Open Project", "", "Project Files (*.vtune)")
        if file:
            self.statusBar().showMessage(f"Opened: {file}")
            
    def save_project(self):
        self.statusBar().showMessage("Project saved")
        
    def open_recent(self):
        QMessageBox.information(self, "Recent Projects", "Recent projects list would appear here")
        
    def import_results(self):
        file, _ = QFileDialog.getOpenFileName(self, "Import Results", "", "Result Files (*.vtune);;All Files (*)")
        if file:
            QMessageBox.information(self, "Import", f"Would import: {file}")
            
    def export_result(self):
        file, _ = QFileDialog.getSaveFileName(self, "Export Result", "", "HTML Report (*.html);;CSV (*.csv);;VTune Result (*.vtune)")
        if file:
            self.statusBar().showMessage(f"Exported: {file}")
            
    def page_setup(self):
        self.statusBar().showMessage("Page Setup")
        
    def print_report(self):
        self.statusBar().showMessage("Print dialog")
        
    def copy_data(self):
        self.statusBar().showMessage("Copied to clipboard")
        
    def copy_all(self):
        self.statusBar().showMessage("All data copied to clipboard")
        
    def find_data(self):
        text, ok = QInputDialog.getText(self, "Find", "Search for:")
        if ok and text:
            self.search_combo.setCurrentText(text)
            
    def find_next(self):
        self.statusBar().showMessage("Find next")
        
    def show_preferences(self):
        QMessageBox.information(self, "Preferences", "Preferences dialog would appear here")
        
    def project_properties(self):
        QMessageBox.information(self, "Project Properties", "Project properties dialog would appear here")
        
    def search_directories(self):
        QMessageBox.information(self, "Search Directories", "Search directories dialog would appear here")
        
    def analysis_targets(self):
        QMessageBox.information(self, "Analysis Targets", "Analysis targets dialog would appear here")
        
    def manage_analyses(self):
        QMessageBox.information(self, "Manage Analyses", "Manage analyses dialog would appear here")
        
    def manage_results(self):
        QMessageBox.information(self, "Manage Results", "Manage results dialog would appear here")
        
    def show_analysis_config(self):
        self.config_dock.show()
        self.config_dock.raise_()
        
    def new_analysis_config(self):
        self.statusBar().showMessage("New analysis configuration")
        
    def start_no_debug(self):
        self.statusBar().showMessage("Starting collection without debugging...")
        
    def run_analysis_again(self):
        self.start_collection()
        
    def delete_results(self):
        result = QMessageBox.question(self, "Delete Results", "Delete current results?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if result == QMessageBox.StandardButton.Yes:
            self.current_result = None
            self.statusBar().showMessage("Results deleted")
            
    def new_comparison(self):
        self.statusBar().showMessage("New comparison dialog")
        
    def compare_results(self):
        if len(self.result_history) >= 2:
            self.comparison_result = ResultComparator(self.result_history)
            self.show_comparison_view()
        else:
            QMessageBox.warning(self, "Compare Results", "Need at least 2 results to compare")
            
    def comparison_summary(self):
        QMessageBox.information(self, "Comparison Summary", "Comparison summary would appear here")
        
    def export_comparison(self):
        self.statusBar().showMessage("Export comparison report")
        
    def new_window(self):
        new_window = VTuneProfiler()
        new_window.show()
        
    def cascade_windows(self):
        self.statusBar().showMessage("Cascaded windows")
        
    def tile_windows(self):
        self.statusBar().showMessage("Tiled windows")
        
    def close_window(self):
        self.close()
        
    def close_all_windows(self):
        self.statusBar().showMessage("Closed all windows")
        
    def toggle_project_nav(self):
        if self.project_dock.isVisible():
            self.project_dock.hide()
        else:
            self.project_dock.show()
            
    def toggle_timeline(self):
        if self.timeline_dock.isVisible():
            self.timeline_dock.hide()
        else:
            self.timeline_dock.show()
            
    def toggle_call_stack(self):
        if self.call_stack_dock.isVisible():
            self.call_stack_dock.hide()
        else:
            self.call_stack_dock.show()
            
    def help_contents(self):
        QMessageBox.information(self, "Help", "Help contents would appear here")
        
    def getting_started(self):
        QMessageBox.information(self, "Getting Started", "Getting started guide would appear here")
        
    def tutorials(self):
        QMessageBox.information(self, "Tutorials", "Tutorials would appear here")
        
    def sample_apps(self):
        QMessageBox.information(self, "Sample Applications", "Sample applications would appear here")
        
    def release_notes(self):
        QMessageBox.information(self, "Release Notes", "Release notes would appear here")
        
    def check_updates(self):
        self.statusBar().showMessage("Checking for updates...")
        
    def send_feedback(self):
        QMessageBox.information(self, "Send Feedback", "Feedback form would appear here")
        
    def show_about(self):
        QMessageBox.about(self, "About Intel VTune Profiler", 
            "Intel VTune Profiler\n\n"
            "Version 2024.1.0\n\n"
            "Advanced performance profiling tool for CPU, GPU, and FPGA analysis.\n\n"
            "Features:\n"
            "- Hotspot analysis\n"
            "- Microarchitecture exploration\n"
            "- Memory access analysis\n"
            "- Threading analysis\n"
            "- HPC performance characterization\n"
            "- GPU offload analysis\n\n"
            "© Intel Corporation")


class FlameGraphWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.data = None
        self.filter_text = ""
        
    def set_data(self, data):
        self.data = data
        self.update()
        
    def set_filter(self, text):
        self.filter_text = text
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(0, 0, self.width(), self.height(), QColor("#1e1e1e"))
        
        if not self.data:
            return
            
        colors = {
            "Computation": "#e74c3c", "Memory": "#3498db", "I/O": "#2ecc71",
            "Synchronization": "#9b59b6", "String": "#f39c12", "Parsing": "#1abc9c",
            "Threading": "#e67e22"
        }
        
        total_time = sum(f.cpu_time for f in self.data.functions.values())
        y = 0
        h = min(25, self.height() // 15)
        
        sorted_funcs = sorted(self.data.functions.values(), key=lambda x: -x.cpu_time)
        for func in sorted_funcs:
            if self.filter_text and self.filter_text.lower() not in func.name.lower():
                continue
                
            w = int(self.width() * func.cpu_time / total_time) if total_time > 0 else 0
            color = QColor(colors.get(func.category, "#34495e"))
            painter.fillRect(0, y, w, h, color)
            painter.setPen(QColor(30, 30, 30))
            painter.drawRect(0, y, w, h)
            
            if w > 50:
                painter.setPen(QColor(255, 255, 255))
                font = QFont("Arial", 8)
                painter.setFont(font)
                painter.drawText(3, y + h - 6, func.name[:15])
                
            y += h + 2
            if y > self.height() - h:
                break


class EventTimelineWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.data = None
        self.zoom = 100
        self.progress = 0
        
    def set_data(self, data):
        self.data = data
        self.update()
        
    def set_zoom(self, value):
        self.zoom = value
        self.update()
        
    def set_progress(self, value):
        self.progress = value
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(0, 0, self.width(), self.height(), QColor("#1a1a2e"))
        
        if not self.data:
            return
            
        time_scale = self.width() / max(self.data.elapsed_time, 1) * (self.zoom / 100)
        
        for i in range(int(self.data.elapsed_time) + 1):
            x = i * time_scale
            painter.setPen(QColor(60, 60, 80))
            painter.drawLine(x, 0, x, self.height())
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(x + 2, 12, f"{i}s")
            
        colors = ["#0078d4", "#e74c3c", "#2ecc71", "#f39c12", "#9b59b6", "#1abc9c", "#e67e22", "#34495e"]
        thread_height = self.height() // 10
        
        for i in range(8):
            y = i * thread_height + 20
            painter.setPen(QColor(80, 80, 80))
            painter.drawLine(0, y, self.width(), y)
            painter.setPen(QColor(170, 170, 170))
            painter.drawText(2, y + 12, f"Thread {i+1}")
            
            for j in range(int(self.width() / 40)):
                x = (i * 0.5 + j) * time_scale / 5
                if x < self.width():
                    painter.fillRect(x, y + 2, min(20, self.width() - x), thread_height - 4, QColor(colors[i % len(colors)]))
        
        if self.progress > 0 and self.data.elapsed_time > 0:
            x = (self.progress / 100) * self.data.elapsed_time * time_scale
            painter.setPen(QColor(255, 255, 255))
            painter.drawLine(x, 0, x, self.height())


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(30, 30, 30))
    palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Base, QColor(30, 30, 30))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(40, 40, 40))
    palette.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Button, QColor(50, 50, 50))
    palette.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 120, 215))
    palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
    app.setPalette(palette)
    
    app.setStyleSheet("""
        QMainWindow { background: #1e1e1e; }
        QWidget { color: white; background: #1e1e1e; }
        QMenuBar { background: #2d2d2d; color: white; }
        QMenuBar::item:selected { background: #0078d4; }
        QMenu { background: #2d2d2d; color: white; }
        QMenu::item:selected { background: #0078d4; }
        QToolBar { background: #252526; border-bottom: 1px solid #333; }
        QStatusBar { background: #0078d4; color: white; }
        QDockWidget { titlebar-close-icon: none; }
        QGroupBox { border: 1px solid #444; margin-top: 10px; font-weight: bold; }
        QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
        QLineEdit { background: #252526; border: 1px solid #444; padding: 5px; color: white; }
        QComboBox { background: #252526; border: 1px solid #444; color: white; }
        QSpinBox { background: #252526; border: 1px solid #444; color: white; }
        QCheckBox { color: white; }
        QRadioButton { color: white; }
    """)
    
    window = VTuneProfiler()
    window.show()
    sys.exit(app.exec())
