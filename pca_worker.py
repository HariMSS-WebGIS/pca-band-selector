# -*- coding: utf-8 -*-
import numpy as np
from .compat import QThread, pyqtSignal
from .pca_engine import run_pca


class PCAWorker(QThread):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(dict)
    error    = pyqtSignal(str)

    MAX_PIXELS = 300_000  # safe limit for any machine

    def __init__(self, layer, band_names):
        super().__init__()
        self.layer      = layer
        self.band_names = band_names

    def run(self):
        try:
            provider     = self.layer.dataProvider()
            n_bands      = provider.bandCount()
            full_rows    = self.layer.height()
            full_cols    = self.layer.width()
            total_pixels = full_rows * full_cols

            if n_bands < 2:
                self.error.emit(
                    f"Only {n_bands} band found.\n\n"
                    "PCA needs at least 2 bands.\n"
                    "Please load a stacked multiband raster."
                )
                return

            # ── Compute read resolution to stay under MAX_PIXELS ──────────
            # This tells GDAL to read at reduced size — no full array ever allocated
            if total_pixels > self.MAX_PIXELS:
                scale     = (self.MAX_PIXELS / total_pixels) ** 0.5
                read_rows = max(10, int(full_rows * scale))
                read_cols = max(10, int(full_cols * scale))
            else:
                read_rows = full_rows
                read_cols = full_cols

            sampled = read_rows * read_cols
            self.progress.emit(5,
                f"Image {full_rows}×{full_cols} ({total_pixels:,} px) → "
                f"sampling {read_rows}×{read_cols} ({sampled:,} px)"
            )

            # ── Read each band at reduced resolution directly ──────────────
            # GDAL handles the resampling — we never allocate the full array
            band_arrays = []
            for i in range(1, n_bands + 1):
                pct = int(5 + (i / n_bands) * 55)
                self.progress.emit(pct,
                    f"Reading band {i}/{n_bands}  ({self.band_names[i-1]})…"
                )

                # Request block at REDUCED size — key fix!
                block  = provider.block(i, self.layer.extent(), read_cols, read_rows)
                nodata = provider.sourceNoDataValue(i)

                # Convert block to numpy using bytearray — fast, no row/col loop
                try:
                    import struct
                    dt = block.dataType()
                    # QgsRasterBlock data types: 1=Byte,2=UInt16,3=Int16,5=Int32,6=Float32,7=Float64
                    fmt_map = {1:'B', 2:'H', 3:'h', 5:'i', 6:'f', 7:'d'}
                    fmt = fmt_map.get(dt, 'f')
                    raw = bytes(block.data())
                    size = struct.calcsize(fmt)
                    n_vals = len(raw) // size
                    vals = struct.unpack(f'{n_vals}{fmt}', raw[:n_vals*size])
                    arr = np.array(vals, dtype=np.float64).reshape(read_rows, read_cols)
                    # Mask nodata
                    arr[arr == nodata] = np.nan
                except Exception:
                    # Fallback: pixel-by-pixel (slower but safe)
                    arr = np.empty((read_rows, read_cols), dtype=np.float64)
                    for r in range(read_rows):
                        for c in range(read_cols):
                            try:
                                if block.isNoData(r, c):
                                    arr[r, c] = np.nan
                                else:
                                    arr[r, c] = float(block.value(r, c))
                            except Exception:
                                arr[r, c] = np.nan

                band_arrays.append(arr)

            self.progress.emit(65, "Running PCA…")
            result = run_pca(band_arrays)
            result["band_names"] = self.band_names
            result["layer_name"] = self.layer.name()
            result["sampled_px"] = sampled
            result["total_px"]   = total_pixels

            self.progress.emit(95, "Building results…")
            self.finished.emit(result)

        except MemoryError:
            self.error.emit(
                "Still out of memory.\n"
                "Please close other applications and try again."
            )
        except Exception as exc:
            self.error.emit(str(exc))
