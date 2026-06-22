# PCA Band Selector — QGIS Plugin

![QGIS](https://img.shields.io/badge/QGIS-3.x%20%7C%204.x-green)
![License](https://img.shields.io/badge/License-GPL%20v2-blue)
![Version](https://img.shields.io/badge/Version-1.0.0-orange)
![Author](https://img.shields.io/badge/Author-Ballu%20Harish-purple)

A QGIS plugin that performs **Principal Component Analysis (PCA)** on multiband raster images (Landsat, Sentinel, AVIRIS, etc.) to identify the most unique and informative band combinations for classification, visualization, and analysis.

---

## 🛰️ Why This Plugin?

When working with multispectral or hyperspectral satellite imagery, many bands carry **redundant (correlated) information**. PCA Band Selector helps you:

- Identify which bands carry the **most unique spectral information**
- Select **optimal band combinations** (2, 3, or 4 bands) for classification
- Understand **inter-band redundancy** through correlation matrix
- Reduce noise by knowing which bands to focus on

---

## ✨ Features

| Feature | Description |
|---|---|
| 📊 Summary | Top unique bands + PCs needed for 95% variance |
| 📈 Explained Variance Chart | Bar + cumulative line chart per PC |
| 🔢 PC Loadings Matrix | Color-coded band contribution per component |
| 🏆 Best Band Combinations | Ranked 2/3/4-band combos (max info, min redundancy) |
| 🔗 Correlation Matrix | Green=low (unique), Red=high (redundant) |
| 💾 Export | Full TXT report + CSV loadings matrix |
| 🧠 Auto Memory Management | Works on any image size — auto downsamples large rasters |
| ⚡ Background Processing | Runs in QThread — QGIS UI stays responsive |

---

## 🖥️ Screenshots

> *(Add screenshots here after first run)*

---

## 📦 Installation

### From QGIS Plugin Repository (Recommended)
1. Open QGIS
2. Plugins → Manage and Install Plugins
3. Search **PCA Band Selector**
4. Click Install

### From ZIP
1. Download `pca_band_selector.zip` from [Releases](https://github.com/HariMSS-WebGIS/pca-band-selector/releases)
2. Plugins → Install from ZIP
3. Select the downloaded ZIP
4. Enable the plugin

---

## 🚀 How to Use

### Step 1 — Prepare your data
You need a **stacked multiband raster** (single .tif with all bands).

If you have individual band files (e.g. Landsat B1.tif, B2.tif...):
```
Raster → Miscellaneous → Merge
→ Add all band files
→ ✅ Tick "Place each input file into a separate band"
→ Save as stack.tif
```

Or via Python Console in QGIS:
```python
import os, processing

folder = r"C:\your\landsat\folder"
band_files = ["B1.TIF", "B2.TIF", "B3.TIF", "B4.TIF", "B5.TIF", "B6.TIF", "B7.TIF"]
full_paths = [os.path.join(folder, b) for b in band_files]
output = os.path.join(folder, "stack.tif")

processing.run("gdal:merge", {'INPUT': full_paths, 'SEPARATE': True, 'OUTPUT': output})
iface.addRasterLayer(output, "Stack")
```

### Step 2 — Run Plugin
1. Click **PCA Band Selector** in the Raster menu or toolbar
2. Select your stacked layer
3. Edit band names if needed (auto-detected)
4. Click **▶ Run PCA Analysis**
5. View results in 6 tabs

### Step 3 — Interpret Results
- **High uniqueness score** = that band carries information no other band has
- **Low correlation** between bands = good combination for classification
- **PC1 explained variance** = how much info is in the first component

---

## 🛰️ Supported Sensors

| Sensor | Bands | Notes |
|---|---|---|
| Landsat 8/9 OLI | B1–B7 | Skip B8 (pan), B10/B11 (thermal) |
| Sentinel-2 | B1–B12 | All 13 bands supported |
| AVIRIS | 224 bands | Auto memory management handles large hyperspectral |
| Any multiband raster | 2–N bands | Generic support |

---

## ⚙️ Technical Details

- **PCA method:** Eigenvalue decomposition of standardized covariance matrix (pure NumPy — no sklearn required)
- **Memory management:** Auto downsamples to 300,000 pixels max — safe for any image size
- **Band uniqueness score:** Weighted sum of |loadings| across PCs, normalized 0–100%
- **Combination scoring:** Uniqueness score minus inter-band correlation penalty
- **Qt compatibility:** Works on both Qt5 (QGIS 3.x) and Qt6 (QGIS 4.x) via `qgis.PyQt` shim

---

## 📋 Requirements

- QGIS 3.0 or higher (including QGIS 4.x)
- Python 3.x (bundled with QGIS)
- NumPy (bundled with QGIS)
- Matplotlib (optional — for variance chart; falls back to table if not available)

---

## 🔬 Use Cases

- **Land use / Land cover classification** — find most discriminating bands
- **Ocean & marine remote sensing** — identify bands sensitive to chlorophyll, SST, turbidity
- **Geological mapping** — select bands that highlight lithological differences
- **Vegetation analysis** — identify bands beyond simple NDVI
- **Change detection** — find bands with maximum temporal variance

---

## 📄 License

This plugin is released under the **GNU General Public License v2.0**.
See [LICENSE](LICENSE) for details.

---

## 👤 Author

**Ballu Harish**
Project Scientist, ICT/ODICT Division
Indian National Centre for Ocean Information Services (INCOIS)
Ministry of Earth Sciences, Government of India

📧 harishmanjualson@gmail.com
🔗 [QGIS Plugins](https://plugins.qgis.org/plugins/pca_band_selector/)
🔗 [GitHub](https://github.com/HariMSS-WebGIS/pca-band-selector)

---

## 🐛 Bug Reports & Feature Requests

Please use the [Issue Tracker](https://github.com/HariMSS-WebGIS/pca-band-selector/issues)

---

## 🙏 Acknowledgements

- QGIS Development Team
- NumPy community
- Indian National Centre for Ocean Information Services (INCOIS)

---

*If this plugin helped your research, please consider giving it a ⭐ on GitHub and a rating on the QGIS Plugin Repository!*
