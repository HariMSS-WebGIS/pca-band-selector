# -*- coding: utf-8 -*-
def classFactory(iface):
    from .pca_band_selector import PCABandSelector
    return PCABandSelector(iface)
