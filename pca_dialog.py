# -*- coding: utf-8 -*-
"""
pca_dialog.py — Main dialog for PCA Band Selector plugin.

All Qt imports come through qgis.PyQt so the plugin runs on both
QGIS 3.x (Qt5 / PyQt5) and QGIS 4.x (Qt6 / PyQt6) unchanged.
"""

import os
import numpy as np

# ── Qt via QGIS shim (works on Qt5 AND Qt6) ──────────────────────────────────
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QTabWidget, QWidget, QTableWidget, QTableWidgetItem,
    QProgressBar, QMessageBox, QHeaderView, QSpinBox, QGroupBox,
    QTextEdit, QFileDialog,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui  import QColor, QFont

# ── QGIS core ────────────────────────────────────────────────────────────────
from qgis.core import QgsProject, QgsRasterLayer

# ── Local ─────────────────────────────────────────────────────────────────────
from .pca_worker import PCAWorker

# ── Optional matplotlib (chart tab) ──────────────────────────────────────────
try:
    import matplotlib
    matplotlib.use("Qt5Agg")          # falls back gracefully on Qt6 builds
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    MPLOK = True
except Exception:
    MPLOK = False


# ─────────────────────────────────────────────────────────────────────────────
class PCADialog(QDialog):

    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.iface   = iface
        self.result  = None
        self.worker  = None
        self.setWindowTitle("PCA Band Selector — Find Most Unique Bands")
        self.setMinimumSize(920, 700)
        self._build_ui()
        self._refresh_layers()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)

        # ── Layer selector ──
        grp = QGroupBox("Input Raster Layer")
        row = QHBoxLayout(grp)
        row.addWidget(QLabel("Layer:"))
        self.layer_combo = QComboBox()
        self.layer_combo.setMinimumWidth(280)
        self.layer_combo.currentIndexChanged.connect(self._on_layer_changed)
        row.addWidget(self.layer_combo)
        row.addSpacing(16)
        self.band_count_lbl = QLabel("Bands: —")
        row.addWidget(self.band_count_lbl)
        row.addStretch()
        root.addWidget(grp)

        # ── Band name table ──
        bgrp = QGroupBox("Band Names  (auto-detected — edit if needed)")
        bl   = QVBoxLayout(bgrp)
        self.band_tbl = QTableWidget(0, 2)
        self.band_tbl.setHorizontalHeaderLabels(["#", "Name"])
        self.band_tbl.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
            if hasattr(QHeaderView, "ResizeMode")   # Qt6
            else QHeaderView.Stretch                # Qt5
        )
        self.band_tbl.setMaximumHeight(130)
        bl.addWidget(self.band_tbl)
        root.addWidget(bgrp)

        # ── Run row ──
        run_row = QHBoxLayout()
        self.run_btn = QPushButton("▶  Run PCA Analysis")
        self.run_btn.setStyleSheet(
            "QPushButton{background:#2196F3;color:white;font-weight:bold;"
            "font-size:13px;padding:7px 22px;border-radius:4px;}"
            "QPushButton:hover{background:#1976D2;}"
            "QPushButton:disabled{background:#90CAF9;}"
        )
        self.run_btn.clicked.connect(self._run_pca)
        run_row.addWidget(self.run_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMinimumWidth(260)
        run_row.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        run_row.addWidget(self.status_lbl)
        run_row.addStretch()
        root.addLayout(run_row)

        # ── Tabs ──
        self.tabs = QTabWidget()
        self.tabs.setVisible(False)
        self.tabs.addTab(self._tab_summary(),     "📊 Summary")
        self.tabs.addTab(self._tab_variance(),    "📈 Variance")
        self.tabs.addTab(self._tab_loadings(),    "🔢 PC Loadings")
        self.tabs.addTab(self._tab_combos(),      "🏆 Best Combos")
        self.tabs.addTab(self._tab_correlation(), "🔗 Correlation")
        self.tabs.addTab(self._tab_export(),      "💾 Export")
        root.addWidget(self.tabs)

        # ── Close ──
        close_row = QHBoxLayout()
        close_row.addStretch()
        btn = QPushButton("Close")
        btn.clicked.connect(self.close)
        close_row.addWidget(btn)
        root.addLayout(close_row)

    # ── Tab builders ─────────────────────────────────────────────────────────

    def _tab_summary(self):
        w = QWidget(); l = QVBoxLayout(w)
        self.summary_txt = QTextEdit()
        self.summary_txt.setReadOnly(True)
        self.summary_txt.setFont(QFont("Courier New", 10))
        l.addWidget(self.summary_txt)
        return w

    def _tab_variance(self):
        w = QWidget(); l = QVBoxLayout(w)
        if MPLOK:
            self.var_fig    = Figure(figsize=(8, 4))
            self.var_canvas = FigureCanvas(self.var_fig)
            l.addWidget(self.var_canvas)
        else:
            l.addWidget(QLabel("ℹ Matplotlib not installed — showing table."))
            self.var_tbl = QTableWidget()
            l.addWidget(self.var_tbl)
        return w

    def _tab_loadings(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel(
            "Each cell = how much a band contributes to that PC.\n"
            "Blue = positive loading, Red = negative.  Higher |value| = stronger contribution."
        ))
        self.load_tbl = QTableWidget()
        l.addWidget(self.load_tbl)
        return w

    def _tab_combos(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel(
            "Bands ranked by uniqueness (max variance, min redundancy).\n"
            "Best combinations scored by uniqueness − correlation penalty."
        ))
        ug = QGroupBox("Band Uniqueness Scores"); ul = QVBoxLayout(ug)
        self.uniq_tbl = QTableWidget(); ul.addWidget(self.uniq_tbl)
        l.addWidget(ug)
        cg = QGroupBox("Recommended Band Combinations"); cl = QVBoxLayout(cg)
        self.combo_tbl = QTableWidget(); cl.addWidget(self.combo_tbl)
        l.addWidget(cg)
        return w

    def _tab_correlation(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel(
            "Inter-band correlation.  Green = low (good — unique info).  "
            "Red = high (redundant).  Choose bands with low correlation."
        ))
        self.corr_tbl = QTableWidget()
        l.addWidget(self.corr_tbl)
        return w

    def _tab_export(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel("Export PCA results:"))
        b1 = QPushButton("📄  Export Full Report (TXT)")
        b1.clicked.connect(self._export_txt)
        l.addWidget(b1)
        b2 = QPushButton("📊  Export Loadings + Uniqueness (CSV)")
        b2.clicked.connect(self._export_csv)
        l.addWidget(b2)
        l.addStretch()
        return w

    # ── Layer helpers ─────────────────────────────────────────────────────────

    def _refresh_layers(self):
        self.layer_combo.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsRasterLayer) and layer.isValid():
                self.layer_combo.addItem(layer.name(), layer.id())
        if self.layer_combo.count() == 0:
            self.run_btn.setEnabled(False)
            self.status_lbl.setText("⚠  No raster layers in project.")

    def _on_layer_changed(self):
        layer = self._current_layer()
        if not layer:
            return
        n = layer.dataProvider().bandCount()
        self.band_count_lbl.setText(f"Bands: {n}")
        self._fill_band_names(layer, n)

    def _fill_band_names(self, layer, n):
        self.band_tbl.setRowCount(n)
        provider = layer.dataProvider()
        for i in range(n):
            num = QTableWidgetItem(str(i + 1))
            num.setFlags(Qt.ItemFlag.NoItemFlags | Qt.ItemFlag.ItemIsEnabled
                         if hasattr(Qt, "ItemFlag") else Qt.NoItemFlags | Qt.ItemIsEnabled)
            self.band_tbl.setItem(i, 0, num)
            try:
                name = provider.generateBandName(i + 1)
            except Exception:
                name = f"Band {i + 1}"
            self.band_tbl.setItem(i, 1, QTableWidgetItem(name))

    def _current_layer(self):
        lid = self.layer_combo.currentData()
        return QgsProject.instance().mapLayer(lid) if lid else None

    def _band_names(self):
        names = []
        for i in range(self.band_tbl.rowCount()):
            item = self.band_tbl.item(i, 1)
            names.append(item.text() if item else f"Band {i+1}")
        return names

    # ── Run ───────────────────────────────────────────────────────────────────

    def _run_pca(self):
        layer = self._current_layer()
        if not layer:
            QMessageBox.warning(self, "No Layer", "Select a raster layer first.")
            return

        # Must have at least 2 bands
        if layer.dataProvider().bandCount() < 2:
            QMessageBox.warning(
                self, "Single Band Image",
                "This layer has only 1 band.\n\n"
                "PCA needs at least 2 bands — you need a STACKED multiband raster.\n\n"
                "How to stack:\n"
                "Raster → Miscellaneous → Merge\n"
                "→ Add all band files (B1, B2, B3...)\n"
                "→ Tick  'Place each input file into a separate band'\n"
                "→ Save as stack.tif\n\n"
                "Then load that stack.tif and run PCA on it."
            )
            return

        self.run_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.tabs.setVisible(False)

        self.worker = PCAWorker(layer, self._band_names())
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _on_progress(self, pct, msg):
        self.progress_bar.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_error(self, msg):
        self.run_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"❌ {msg}")
        QMessageBox.critical(self, "PCA Error", msg)

    def _on_finished(self, result):
        self.result = result
        self.run_btn.setEnabled(True)
        self.progress_bar.setValue(100)
        self.status_lbl.setText("✅  PCA complete!")
        self._fill_all(result)
        self.tabs.setVisible(True)
        self.tabs.setCurrentIndex(0)

    # ── Fill results ──────────────────────────────────────────────────────────

    def _fill_all(self, r):
        self._fill_summary(r)
        self._fill_variance(r)
        self._fill_loadings(r)
        self._fill_combos(r)
        self._fill_correlation(r)

    # ── Summary tab ──
    def _fill_summary(self, r):
        n      = r["n_bands"]
        names  = r["band_names"]
        evr    = r["explained_variance_ratio"]
        u      = r["uniqueness_scores"]

        cum = 0; pcs95 = 0
        for i, v in enumerate(evr):
            cum += v; pcs95 = i + 1
            if cum >= 95: break

        ranked = sorted(range(n), key=lambda i: u[i], reverse=True)
        best3  = r["best_combinations"].get(3, [])
        best3_names = (
            " + ".join(names[i] for i in best3[0][0]) if best3 else "N/A"
        )

        sampled = r.get("sampled_px", 0)
        total   = r.get("total_px", 0)
        pct_used = (sampled/total*100) if total else 100

        lines = [
            "=" * 62,
            f"  PCA BAND ANALYSIS — {r['layer_name']}",
            "=" * 62,
            f"  Total bands        : {n}",
            f"  Pixels sampled     : {sampled:,} / {total:,} ({pct_used:.1f}%)",
            f"  PCs for 95% var    : {pcs95} out of {n}",
            "",
            "  TOP MOST UNIQUE BANDS:",
        ]
        for rank, bi in enumerate(ranked[:min(5, n)]):
            lines.append(f"    #{rank+1}  {names[bi]:<22s}  score {u[bi]:.1f}%")

        lines += ["", "  EXPLAINED VARIANCE PER PRINCIPAL COMPONENT:"]
        cum = 0
        for i, v in enumerate(evr):
            cum += v
            bar = "█" * max(1, int(v / 2))
            lines.append(f"    PC{i+1:2d}  {v:5.1f}%  cumul {cum:5.1f}%  {bar}")

        lines += [
            "",
            "  RECOMMENDED BEST 3-BAND COMBINATION:",
            f"    {best3_names}",
            "    (maximises uniqueness, minimises inter-band correlation)",
            "",
            "=" * 62,
        ]
        self.summary_txt.setPlainText("\n".join(lines))

    # ── Variance tab ──
    def _fill_variance(self, r):
        evr = r["explained_variance_ratio"]
        cum = list(np.cumsum(evr))
        pcs = [f"PC{i+1}" for i in range(len(evr))]

        if MPLOK:
            self.var_fig.clear()
            ax1 = self.var_fig.add_subplot(111)
            ax1.bar(pcs, evr, color="#2196F3", alpha=0.8, label="Variance %")
            ax2 = ax1.twinx()
            ax2.plot(pcs, cum, "r-o", linewidth=2, markersize=5, label="Cumulative %")
            ax2.axhline(95, color="green", linestyle="--", alpha=0.7, label="95% line")
            ax1.set_xlabel("Principal Component")
            ax1.set_ylabel("Explained Variance (%)", color="#2196F3")
            ax2.set_ylabel("Cumulative (%)", color="red")
            ax1.set_title("PCA Explained Variance")
            h1, l1 = ax1.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            ax1.legend(h1 + h2, l1 + l2, loc="center right")
            self.var_fig.tight_layout()
            self.var_canvas.draw()
        else:
            self.var_tbl.setRowCount(len(evr))
            self.var_tbl.setColumnCount(3)
            self.var_tbl.setHorizontalHeaderLabels(["PC", "Variance %", "Cumulative %"])
            for i, (v, c) in enumerate(zip(evr, cum)):
                self.var_tbl.setItem(i, 0, QTableWidgetItem(f"PC{i+1}"))
                self.var_tbl.setItem(i, 1, QTableWidgetItem(f"{v:.2f}%"))
                self.var_tbl.setItem(i, 2, QTableWidgetItem(f"{c:.2f}%"))

    # ── Loadings tab ──
    def _fill_loadings(self, r):
        loadings = r["loadings"]
        names    = r["band_names"]
        n        = r["n_bands"]
        self.load_tbl.setRowCount(n)
        self.load_tbl.setColumnCount(n)
        self.load_tbl.setHorizontalHeaderLabels([f"PC{i+1}" for i in range(n)])
        self.load_tbl.setVerticalHeaderLabels(names)
        for row in range(n):
            for col in range(n):
                val  = loadings[row][col]
                item = QTableWidgetItem(f"{val:.3f}")
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag")
                    else Qt.AlignCenter
                )
                intensity = min(int(abs(val) * 200), 200)
                if val >= 0:
                    item.setBackground(QColor(200 - intensity // 2, 200 - intensity // 2, 255))
                else:
                    item.setBackground(QColor(255, 200 - intensity // 2, 200 - intensity // 2))
                self.load_tbl.setItem(row, col, item)
        self.load_tbl.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch if hasattr(QHeaderView, "ResizeMode")
            else QHeaderView.Stretch
        )

    # ── Combos tab ──
    def _fill_combos(self, r):
        names = r["band_names"]
        u     = r["uniqueness_scores"]
        n     = r["n_bands"]

        ranked = sorted(range(n), key=lambda i: u[i], reverse=True)
        self.uniq_tbl.setRowCount(n)
        self.uniq_tbl.setColumnCount(3)
        self.uniq_tbl.setHorizontalHeaderLabels(["Rank", "Band Name", "Uniqueness %"])
        max_u = max(u) or 1
        for rank, bi in enumerate(ranked):
            self.uniq_tbl.setItem(rank, 0, QTableWidgetItem(f"#{rank+1}"))
            self.uniq_tbl.setItem(rank, 1, QTableWidgetItem(names[bi]))
            si = QTableWidgetItem(f"{u[bi]:.2f}%")
            si.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag")
                else Qt.AlignCenter
            )
            g = int((u[bi] / max_u) * 180)
            si.setBackground(QColor(255 - g, 255, 255 - g))
            self.uniq_tbl.setItem(rank, 2, si)
        self.uniq_tbl.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch if hasattr(QHeaderView, "ResizeMode")
            else QHeaderView.Stretch
        )

        rows = []
        clr  = {"2-band": "#E3F2FD", "3-band": "#E8F5E9", "4-band": "#FFF3E0"}
        for size in [2, 3, 4]:
            for combo, score in r["best_combinations"].get(size, [])[:3]:
                label = f"{size}-band"
                rows.append((label, " + ".join(names[i] for i in combo), f"{score:.2f}"))

        self.combo_tbl.setRowCount(len(rows))
        self.combo_tbl.setColumnCount(3)
        self.combo_tbl.setHorizontalHeaderLabels(["Type", "Band Combination", "Score"])
        for i, (t, bands, score) in enumerate(rows):
            for col, val in enumerate([t, bands, score]):
                item = QTableWidgetItem(val)
                item.setBackground(QColor(clr[t]))
                self.combo_tbl.setItem(i, col, item)
        self.combo_tbl.horizontalHeader().setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch if hasattr(QHeaderView, "ResizeMode")
            else QHeaderView.Stretch
        )

    # ── Correlation tab ──
    def _fill_correlation(self, r):
        corr  = r["correlation_matrix"]
        names = r["band_names"]
        n     = r["n_bands"]
        self.corr_tbl.setRowCount(n)
        self.corr_tbl.setColumnCount(n)
        self.corr_tbl.setHorizontalHeaderLabels(names)
        self.corr_tbl.setVerticalHeaderLabels(names)
        for row in range(n):
            for col in range(n):
                val  = corr[row][col]
                item = QTableWidgetItem(f"{val:.3f}")
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag")
                    else Qt.AlignCenter
                )
                if row == col:
                    item.setBackground(QColor(200, 200, 200))
                elif abs(val) > 0.8:
                    item.setBackground(QColor(255, 110, 110))   # red — high corr
                elif abs(val) > 0.5:
                    item.setBackground(QColor(255, 210, 100))   # orange — medium
                else:
                    item.setBackground(QColor(160, 240, 160))   # green — low
                self.corr_tbl.setItem(row, col, item)
        self.corr_tbl.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch if hasattr(QHeaderView, "ResizeMode")
            else QHeaderView.Stretch
        )

    # ── Export ────────────────────────────────────────────────────────────────

    def _export_txt(self):
        if not self.result: return
        path, _ = QFileDialog.getSaveFileName(self, "Save Report", "", "Text Files (*.txt)")
        if not path: return
        r = self.result
        with open(path, "w") as f:
            f.write(self.summary_txt.toPlainText())
            f.write("\n\nLOADINGS MATRIX (rows=bands, cols=PCs):\n")
            f.write("Band\t" + "\t".join(f"PC{i+1}" for i in range(r["n_bands"])) + "\n")
            for bi, name in enumerate(r["band_names"]):
                vals = "\t".join(f"{r['loadings'][bi][pc]:.4f}" for pc in range(r["n_bands"]))
                f.write(f"{name}\t{vals}\n")
        QMessageBox.information(self, "Saved", f"Report saved:\n{path}")

    def _export_csv(self):
        if not self.result: return
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if not path: return
        r = self.result; n = r["n_bands"]
        with open(path, "w") as f:
            header = "Band," + ",".join(f"PC{i+1}" for i in range(n)) + ",Uniqueness_%\n"
            f.write(header)
            for bi, name in enumerate(r["band_names"]):
                vals = ",".join(f"{r['loadings'][bi][pc]:.4f}" for pc in range(n))
                f.write(f"{name},{vals},{r['uniqueness_scores'][bi]:.2f}\n")
        QMessageBox.information(self, "Saved", f"CSV saved:\n{path}")
