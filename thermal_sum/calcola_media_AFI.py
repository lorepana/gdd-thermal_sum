import os
import sys
import timeit
import shutil as sh
from datetime import datetime
import numpy
from osgeo import gdal
from rum_utility import RumObject
from globecast_geodesy import Geodesy
import pandas as pd
import numpy as np
import geopandas as gpd
import xarray as xr
from datetime import datetime
import matplotlib.pyplot as plt
import rasterio
from rasterio.enums import Resampling
# from rasterio.warp import reproject, Resampling
import rioxarray
import dask
from dask.diagnostics import ProgressBar
import glob
from dask.distributed import Client
# client = Client(n_workers=4, threads_per_worker=2, memory_limit="16GB")
# print(client.dashboard_link)

base_input_dir = "X:\\dev\\thermal_time_series\\thermal_sum\\data\\input\\copernicus_cty"
output_dir = "X:\\dev\\thermal_time_series\\thermal_sum\\data\\input\\copernicus_cty\\MEAN_AFI"
year_list = [yr for yr in range(2017, 2024)]
crop_list = [1110,1120,1130,1320,1410,1420,1430]
d = pd.to_datetime(year_list, format='%Y')
# Create variable used for time axis
time_var = xr.Variable('time', d)
# time_var = xr.Variable('time', pd.to_datetime(year_list), '%Y')

for cr in crop_list:
    file_list = []
    for yr in year_list:
        print('cerco in : ' + str(base_input_dir + os.sep + 'LC_' + str(yr) + os.sep + "AFI"))
        for fn in os.listdir(base_input_dir + os.sep + 'LC_' + str(yr) + os.sep + "AFI"):
            if os.path.basename(fn) == 'AFI_' + str(cr) + '.tif':
                file_list.append(base_input_dir + os.sep + 'LC_' + str(yr) + os.sep + "AFI" + os.sep + fn)
    print(file_list)
    da_crop_afi = xr.concat(
            [rioxarray.open_rasterio(i, chunks={'x': 'auto', 'y': 'auto'}) for i in file_list], dim=time_var)
    print(da_crop_afi)
    da_crop_afi_mean = da_crop_afi.mean(dim='time').astype('uint8')
    output_raster = output_dir + os.sep + 'MEANAFI_' + str(cr) + '.tif'
    with ProgressBar():
        da_crop_afi_mean.rio.to_raster(
            output_raster,
            driver="GTiff",
            dtype=np.uint8,
            nodata=0,
            compress="LZW",
            tiled=True,
            windowed=True,  # scrive tile per tile senza caricare tutto in RAM
            blockxsize=16384,
            blockysize=16384,
            # lock=dask.utils.SerializableLock()
            lock=False
        )