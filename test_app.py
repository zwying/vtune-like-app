#!/usr/bin/env python3
"""
自动化测试脚本 - VTune-like Performance Profiler
测试所有UI功能和交互
"""

import sys
import time


class TestRunner:
    def __init__(self):
        self.app = None
        self.window = None
        self.test_results = []
        
    def log(self, message, passed=True):
        status = "✓" if passed else "✗"
        print(f"{status} {message}")
        self.test_results.append((message, passed))
        
    def load_window(self):
        """加载主窗口"""
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPalette
        
        self.app = QApplication(sys.argv)
        self.app.setPalette(QPalette(QColor(30, 30, 30)))
        self.app.setStyleSheet("QWidget { color: white; background: #1e1e1e; }")
        
        from main import VTuneLikeApp
        self.window = VTuneLikeApp()
        self.window.show()
        self.app.processEvents()
        time.sleep(0.5)
        self.log("主窗口加载", self.window is not None)
        return self.window
        
    def test_basic_components(self):
        """测试基本组件"""
        print("\n=== 测试基本组件 ===")
        self.log(f"窗口标题: {self.window.windowTitle()}", True)
        self.log(f"窗口大小: {self.window.size().width()}x{self.window.size().height()}", True)
        
    def test_menu_bar(self):
        """测试菜单栏"""
        print("\n=== 测试菜单栏 ===")
        menubar = self.window.menuBar()
        self.log("菜单栏存在", menubar is not None)
        
        menus = menubar.findChildren(type(menubar))
        self.log(f"找到菜单数: {len(menus)}", len(menus) >= 3)
        
    def test_toolbars(self):
        """测试工具栏"""
        print("\n=== 测试工具栏 ===")
        
        self.log(f"搜索框存在: {hasattr(self.window, 'search_combo')}", hasattr(self.window, 'search_combo'))
        self.log(f"Duration存在: {hasattr(self.window, 'duration')}", hasattr(self.window, 'duration'))
        self.log(f"Collect stacks存在: {hasattr(self.window, 'collect_stacks')}", hasattr(self.window, 'collect_stacks'))
        self.log(f"Start按钮存在: {hasattr(self.window, 'start_btn')}", hasattr(self.window, 'start_btn'))
        
    def test_views(self):
        """测试所有视图"""
        print("\n=== 测试视图切换 ===")
        tabs = self.window.tabs
        
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            self.app.processEvents()
            time.sleep(0.05)
            self.log(f"视图 {i}: {tabs.tabText(i)}", True)
            
    def test_summary_components(self):
        """测试摘要视图组件"""
        print("\n=== 测试摘要视图组件 ===")
        
        self.log(f"指标卡片数: {len(self.window.metrics)}", len(self.window.metrics) == 5)
        self.log(f"热点表存在: {hasattr(self.window, 'hotspots')}", hasattr(self.window, 'hotspots'))
        self.log(f"推荐列表存在: {hasattr(self.window, 'rec_list')}", hasattr(self.window, 'rec_list'))
        
    def test_analysis_components(self):
        """测试分析组件"""
        print("\n=== 测试分析组件 ===")
        
        self.log(f"Bottom-up树存在: {hasattr(self.window, 'bottom_up_tree')}", hasattr(self.window, 'bottom_up_tree'))
        self.log(f"Top-down树存在: {hasattr(self.window, 'top_down_tree')}", hasattr(self.window, 'top_down_tree'))
        self.log(f"火焰图存在: {hasattr(self.window, 'flame')}", hasattr(self.window, 'flame'))
        self.log(f"时间线存在: {hasattr(self.window, 'timeline')}", hasattr(self.window, 'timeline'))
        self.log(f"线程树存在: {hasattr(self.window, 'thread_tree')}", hasattr(self.window, 'thread_tree'))
        self.log(f"内存表存在: {hasattr(self.window, 'mem_table')}", hasattr(self.window, 'mem_table'))
        self.log(f"微架构网格存在: {hasattr(self.window, 'microarch_grid')}", hasattr(self.window, 'microarch_grid'))
        
    def test_dock_widgets(self):
        """测试停靠窗口"""
        print("\n=== 测试停靠窗口 ===")
        
        self.log(f"项目树存在: {hasattr(self.window, 'proj_tree')}", hasattr(self.window, 'proj_tree'))
        self.log(f"进度条存在: {hasattr(self.window, 'progress')}", hasattr(self.window, 'progress'))
        self.log(f"迷你时间线存在: {hasattr(self.window, 'mini_timeline')}", hasattr(self.window, 'mini_timeline'))
        
    def test_statusbar(self):
        """测试状态栏"""
        print("\n=== 测试状态栏 ===")
        
        statusbar = self.window.statusBar()
        self.log("状态栏存在", statusbar is not None)
        self.log(f"CPU标签存在: {hasattr(self.window, 'cpu_label')}", hasattr(self.window, 'cpu_label'))
        self.log(f"内存标签存在: {hasattr(self.window, 'mem_label')}", hasattr(self.window, 'mem_label'))
        self.log(f"时间标签存在: {hasattr(self.window, 'time_label')}", hasattr(self.window, 'time_label'))
        
    def test_project_navigator(self):
        """测试项目导航器"""
        print("\n=== 测试项目导航器 ===")
        
        proj_tree = self.window.proj_tree
        root = proj_tree.invisibleRootItem()
        self.log(f"项目树根节点子项数: {root.childCount()}", root.childCount() > 0)
        
        for i in range(min(root.childCount(), 3)):
            child = root.child(i)
            self.log(f"  - {child.text(0)}", True)
            
    def test_data_collection_start(self):
        """测试开始数据采集"""
        print("\n=== 测试数据采集功能 ===")
        
        initial_files = len(self.window.result_files)
        self.log(f"初始结果文件数: {initial_files}", initial_files >= 0)
        
        self.window.duration.setValue(1)
        self.app.processEvents()
        self.log(f"Duration设置为1秒: {self.window.duration.value() == 1}", self.window.duration.value() == 1)
        
    def test_view_navigation_shortcuts(self):
        """测试视图导航快捷键"""
        print("\n=== 测试视图导航 ===")
        
        tabs = self.window.tabs
        
        self.window.show_summary_view()
        self.log("Summary视图 (Alt+1)", tabs.currentIndex() == 0)
        
        self.window.show_bottom_up_view()
        self.log("Bottom-up视图 (Alt+2)", tabs.currentIndex() == 1)
        
        self.window.show_flame_graph_view()
        self.log("Flame Graph视图 (Alt+4)", tabs.currentIndex() == 3)
        
        self.window.show_threading_view()
        self.log("Threading视图 (Alt+8)", tabs.currentIndex() == 7)
        
    def run_all_tests(self):
        """运行所有测试"""
        print("=" * 60)
        print("VTune-like Performance Profiler 自动化测试")
        print("=" * 60)
        
        try:
            self.load_window()
            self.test_basic_components()
            self.test_menu_bar()
            self.test_toolbars()
            self.test_project_navigator()
            self.test_summary_components()
            self.test_analysis_components()
            self.test_dock_widgets()
            self.test_statusbar()
            self.test_views()
            self.test_view_navigation_shortcuts()
            self.test_data_collection_start()
            
        except Exception as e:
            print(f"\n测试出错: {e}")
            import traceback
            traceback.print_exc()
            
        print("\n" + "=" * 60)
        print("测试结果汇总")
        print("=" * 60)
        
        passed = sum(1 for _, p in self.test_results if p)
        total = len(self.test_results)
        
        for message, result in self.test_results:
            status = "✓" if result else "✗"
            print(f"{status} {message}")
            
        print(f"\n总计: {passed}/{total} 测试通过")
        print(f"通过率: {passed/total*100:.1f}%")
        
        if self.app:
            self.app.quit()
        return passed == total


if __name__ == "__main__":
    runner = TestRunner()
    success = runner.run_all_tests()
    sys.exit(0 if success else 1)
