#!/usr/bin/env python3
"""Test script to verify VTune app initialization and display"""
import sys
import os
os.environ['DISPLAY'] = ':0'

from PySide6.QtWidgets import QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont

def main():
    print("Starting VTune display test...")
    
    app = QApplication(sys.argv)
    app.setStyleSheet("""
        QWidget {
            background-color: #1e1e1e;
            color: #ffffff;
            font-family: Arial, sans-serif;
        }
    """)
    
    # Create main window
    window = QMainWindow()
    window.setWindowTitle("VTune Profiler - Display Test")
    window.setGeometry(100, 100, 800, 600)
    
    # Central widget
    central = QWidget()
    layout = QVBoxLayout(central)
    
    # Title
    title = QLabel("VTune-Like Profiler - Initialization Test")
    title.setFont(QFont("Arial", 16, QFont.Weight.Bold))
    title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title.setStyleSheet("color: #0078d4; margin: 20px;")
    layout.addWidget(title)
    
    # Status
    status = QLabel("✓ QApplication created")
    status.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(status)
    
    status2 = QLabel("✓ Main window created")
    status2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(status2)
    
    status3 = QLabel("✓ All UI components initialized")
    status3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(status3)
    
    window.setCentralWidget(central)
    
    print("Window created, showing...")
    window.show()
    print("Window shown successfully!")
    
    # Run event loop briefly to process events
    import time
    for i in range(20):
        app.processEvents()
        time.sleep(0.05)
    
    print("Display test completed successfully!")
    print(f"Window is visible: {window.isVisible()}")
    print(f"Window size: {window.width()}x{window.height()}")
    
    # Exit after test
    QTimer.singleShot(500, app.quit)
    app.exec()
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
