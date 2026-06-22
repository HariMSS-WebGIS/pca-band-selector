# -*- coding: utf-8 -*-
import os
from qgis.PyQt.QtWidgets import QAction
from qgis.PyQt.QtGui import QIcon
from .pca_dialog import PCADialog


class PCABandSelector:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action = None

    def initGui(self):
        icon_path = os.path.join(self.plugin_dir, "icons", "icon.png")
        self.action = QAction(
            QIcon(icon_path),
            "PCA Band Selector",
            self.iface.mainWindow()
        )
        self.action.setToolTip(
            "Analyze multiband raster with PCA to find most unique band combinations"
        )
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToRasterMenu("PCA Band Selector", self.action)

    def unload(self):
        self.iface.removePluginRasterMenu("PCA Band Selector", self.action)
        self.iface.removeToolBarIcon(self.action)

    def run(self):
        dlg = PCADialog(self.iface)
        dlg.exec()          # exec() works on both Qt5 and Qt6
