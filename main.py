import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTreeWidget, QTreeWidgetItem, QToolBar, QToolButton,
    QLabel, QStatusBar, QMenuBar, QMenu, QDockWidget, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QProgressBar,
    QComboBox, QLineEdit, QPushButton, QFrame, QTabWidget, QSizePolicy
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QAction, QFont, QColor, QPalette


class VTuneLikeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Performance Profiler - 类似 Intel VTune")
        self.setGeometry(100, 100, 1400, 900)
        self.setup_ui()

    def setup_ui(self):
        self.setup_menubar()
        self.setup_toolbar()
        self.setup_central_widget()
        self.setup_statusbar()

    def setup_menubar(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件")
        file_menu.addAction("新建项目")
        file_menu.addAction("打开结果")
        file_menu.addAction("保存结果")
        file_menu.addSeparator()
        file_menu.addAction("退出")

        analysis_menu = menubar.addMenu("分析")
        analysis_menu.addAction("热点分析")
        analysis_menu.addAction("微架构分析")
        analysis_menu.addAction("内存访问分析")
        analysis_menu.addAction("线程并发分析")

        view_menu = menubar.addMenu("视图")
        view_menu.addAction("摘要视图")
        view_menu.addAction("调用栈视图")
        view_menu.addAction("时间线视图")

        help_menu = menubar.addMenu("帮助")
        help_menu.addAction("文档")
        help_menu.addAction("关于")

    def setup_toolbar(self):
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(toolbar)

        new_action = QAction("新建项目", self)
        toolbar.addAction(new_action)

        open_action = QAction("打开结果", self)
        toolbar.addAction(open_action)

        toolbar.addSeparator()

        analyze_btn = QToolButton()
        analyze_btn.setText("开始分析")
        toolbar.addWidget(analyze_btn)

        stop_action = QAction("停止", self)
        toolbar.addSeparator()
        toolbar.addAction(stop_action)

        toolbar.addSeparator()

        refresh_action = QAction("刷新", self)
        toolbar.addAction(refresh_action)

        export_btn = QToolButton()
        export_btn.setText("导出报告")
        toolbar.addWidget(export_btn)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)

        search_combo = QComboBox()
        search_combo.setPlaceholderText("搜索函数、模块...")
        search_combo.setFixedWidth(250)
        toolbar.addWidget(search_combo)

    def setup_central_widget(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_panel = self.create_left_panel_dock()
        center_panel = self.create_center_panel()
        right_panel = self.create_right_panel()

        splitter.addWidget(left_panel)
        splitter.addWidget(center_panel)
        splitter.addWidget(right_panel)

        splitter.setSizes([250, 700, 350])

        main_layout.addWidget(splitter)

    def create_left_panel_dock(self):
        dock = QDockWidget("项目浏览器", self)
        dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea |
                           Qt.DockWidgetArea.RightDockWidgetArea)
        dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)

        tree_widget = QTreeWidget()
        tree_widget.setHeaderLabels(["名称", "类型"])

        project_item = QTreeWidgetItem(tree_widget, ["MyProject", "项目"])
        project_item.setExpanded(True)

        result_item = QTreeWidgetItem(project_item, ["结果", "文件夹"])
        result_item.setExpanded(True)

        QTreeWidgetItem(result_item, ["hotspot_analysis", "结果"])
        QTreeWidgetItem(result_item, ["memory_analysis", "结果"])
        QTreeWidgetItem(result_item, ["thread_analysis", "结果"])

        config_item = QTreeWidgetItem(project_item, ["配置", "文件夹"])
        QTreeWidgetItem(config_item, ["hotspot_config", "配置"])
        QTreeWidgetItem(config_item, ["memory_config", "配置"])

        dock.setWidget(tree_widget)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        return dock

    def create_center_panel(self):
        panel = QWidget()

        layout = QVBoxLayout(panel)

        summary_frame = self.create_summary_frame()
        timeline_frame = self.create_timeline_frame()
        hotspot_frame = self.create_hotspot_frame()

        layout.addWidget(summary_frame)
        layout.addWidget(timeline_frame)
        layout.addWidget(hotspot_frame)

        return panel

    def create_summary_frame(self):
        frame = QFrame()
        frame.setFrameStyle(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(frame)

        title = QLabel("分析摘要")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(title)

        info_grid = QWidget()
        grid_layout = QHBoxLayout(info_grid)

        self.add_info_card(grid_layout, "分析类型", "热点分析 (Hotspots)")
        self.add_info_card(grid_layout, "目标应用", "benchmark.exe")
        self.add_info_card(grid_layout, "执行时间", "12.5s")
        self.add_info_card(grid_layout, "CPU 时间", "45.2s")

        layout.addWidget(info_grid)

        progress_bar = QProgressBar()
        progress_bar.setValue(100)
        progress_bar.setFormat("分析完成")
        layout.addWidget(progress_bar)

        return frame

    def add_info_card(self, parent_layout, label, value):
        card = QFrame()
        card.setFrameStyle(QFrame.Shape.StyledPanel)
        card_layout = QVBoxLayout(card)

        title = QLabel(label)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(title)

        value_label = QLabel(value)
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        card_layout.addWidget(value_label)

        parent_layout.addWidget(card)

    def create_timeline_frame(self):
        frame = QFrame()
        frame.setFrameStyle(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(frame)

        title = QLabel("时间线")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(title)

        timeline_visual = QWidget()
        timeline_visual.setMinimumHeight(100)
        timeline_visual.setStyleSheet("background-color: #1a1a2e; border: 1px solid #333;")
        layout.addWidget(timeline_visual)

        return frame

    def create_hotspot_frame(self):
        frame = QFrame()
        frame.setFrameStyle(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(frame)

        title = QLabel("热点函数")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(title)

        table = QTableWidget(10, 5)
        table.setHorizontalHeaderLabels(["函数", "模块", "CPU时间", "占比", "调用次数"])

        data = [
            ("matrix_multiply", "math_lib.dll", "15.2s", "33.6%", "1,234,567"),
            ("vector_add", "math_lib.dll", "8.1s", "17.9%", "2,456,789"),
            ("sort_array", "utils.dll", "5.3s", "11.7%", "567,890"),
            ("hash_compute", "crypto.dll", "4.2s", "9.3%", "3,456,789"),
            ("memcpy", "libc.dll", "3.1s", "6.9%", "12,345,678"),
            ("string_compare", "libc.dll", "2.8s", "6.2%", "8,765,432"),
            ("parse_xml", "parser.dll", "2.1s", "4.6%", "456,789"),
            ("network_send", "network.dll", "1.5s", "3.3%", "123,456"),
            ("file_read", "io.dll", "1.2s", "2.7%", "987,654"),
            ("allocate", "memory.dll", "1.0s", "2.2%", "2,345,678"),
        ]

        for row, row_data in enumerate(data):
            for col, value in enumerate(row_data):
                item = QTableWidgetItem(value)
                if col == 0:
                    item.setForeground(QColor(0, 150, 255))
                table.setItem(row, col, item)

        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        table.setAlternatingRowColors(True)
        layout.addWidget(table)

        return frame

    def create_right_panel(self):
        config_widget = QWidget()
        config_layout = QVBoxLayout(config_widget)

        section = QLabel("分析配置")
        section.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        config_layout.addWidget(section)

        config_layout.addWidget(QLabel("分析类型:"))
        combo = QComboBox()
        combo.addItems(["热点分析", "微架构分析", "内存访问分析", "线程并发分析"])
        config_layout.addWidget(combo)

        config_layout.addWidget(QLabel("目标应用:"))
        target_input = QLineEdit("benchmark.exe")
        config_layout.addWidget(target_input)

        config_layout.addWidget(QLabel("参数:"))
        param_input = QLineEdit("-iterations=100")
        config_layout.addWidget(param_input)

        config_layout.addSpacing(20)

        section2 = QLabel("性能指标")
        section2.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        config_layout.addWidget(section2)

        metrics = [
            ("IPC", "1.42"),
            ("CPU 利用率", "87.3%"),
            ("缓存命中率", "94.2%"),
            ("分支预测准确率", "91.5%"),
            ("内存带宽", "12.5 GB/s"),
        ]

        for name, value in metrics:
            row = QHBoxLayout()
            row.addWidget(QLabel(name))
            row.addWidget(QLabel(value))
            config_layout.addLayout(row)

        config_layout.addStretch()

        run_btn = QPushButton("开始分析")
        run_btn.setMinimumHeight(40)
        run_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                font-size: 14px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
        """)
        config_layout.addWidget(run_btn)

        return config_widget

    def setup_statusbar(self):
        status_bar = QStatusBar()
        self.setStatusBar(status_bar)

        status_bar.showMessage("就绪")

        cpu_label = QLabel("CPU: 45%")
        status_bar.addPermanentWidget(cpu_label)

        mem_label = QLabel("内存: 4.2 GB")
        status_bar.addPermanentWidget(mem_label)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(30, 30, 40))
    palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Base, QColor(40, 40, 50))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(50, 50, 60))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(60, 60, 70))
    palette.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Button, QColor(50, 50, 60))
    palette.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
    palette.setColor(QPalette.ColorRole.Link, QColor(0, 150, 255))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 120, 215))
    palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
    app.setPalette(palette)

    window = VTuneLikeApp()
    window.show()
    sys.exit(app.exec())
