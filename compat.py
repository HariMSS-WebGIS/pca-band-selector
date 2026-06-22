# -*- coding: utf-8 -*-
"""
compat.py — Qt5 / Qt6 compatibility shim.

QGIS ships its own qgis.PyQt wrapper that resolves to the correct
Qt version at runtime (PyQt5 on QGIS 3.x, PyQt6 on QGIS 4.x).
Always import via qgis.PyQt — never from PyQt5 or PyQt6 directly.
"""

# ── Widgets ──────────────────────────────────────────────────────────────────
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QTabWidget, QWidget, QTableWidget, QTableWidgetItem,
    QProgressBar, QMessageBox, QHeaderView, QSpinBox, QGroupBox,
    QTextEdit, QFileDialog, QSizePolicy, QApplication,
)

# ── Core ─────────────────────────────────────────────────────────────────────
from qgis.PyQt.QtCore import Qt, QThread, pyqtSignal, QSize

# ── GUI ──────────────────────────────────────────────────────────────────────
from qgis.PyQt.QtGui import QColor, QFont, QIcon

# Re-export everything so other modules just do:
#   from .compat import QDialog, QThread, Qt, ...
__all__ = [
    "QDialog", "QVBoxLayout", "QHBoxLayout", "QPushButton", "QLabel",
    "QComboBox", "QTabWidget", "QWidget", "QTableWidget", "QTableWidgetItem",
    "QProgressBar", "QMessageBox", "QHeaderView", "QSpinBox", "QGroupBox",
    "QTextEdit", "QFileDialog", "QSizePolicy", "QApplication",
    "Qt", "QThread", "pyqtSignal", "QSize",
    "QColor", "QFont", "QIcon",
]
