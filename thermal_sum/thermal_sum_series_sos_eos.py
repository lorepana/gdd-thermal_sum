import logging
import os
import sys
import math
import timeit
import shutil as sh
import cx_Oracle as oracle
import xarray as xr
import numpy as np
import pandas as pd
import geopandas as gpd
from rum_utility import RumObject
import matplotlib.pyplot as plt
from datetime import datetime
import rasterio
from rasterio.enums import Resampling
# from rasterio.warp import reproject, Resampling
import rioxarray
from osgeo import gdal
import gc
import dask.dataframe as dd
from dask.distributed import Client

xr.set_options(display_expand_data=False)
# client = Client(processes=False, threads_per_worker=4, n_workers=4, memory_limit='10GB')

print(datetime.now())

conf_file = 'x:/dev/thermal_time_series/thermal_sum/conf/geoMan.cfg'
arg_dict = {}
cf = open(conf_file, 'r')
for line in cf.readlines():
    line = line.replace(' ', '')
    if line[0] != '#' and line[0] != ' ' and line[0] != '\n':
        arg, val = line.split('=')
        arg_dict.update({arg: val[:-1]})
cf.close()

def get_feature_extent(shapefile_path, feature_id):
    """
    Read a polygon shapefile, select a feature by an ID, and retrieve its extent.

    :param shapefile_path: Path to the polygon shapefile
    :param feature_id: The ID of the feature to select
    :return: A tuple representing the geographic extent (minx, miny, maxx, maxy)
    """
    # Load the shapefile into a GeoDataFrame
    gdf = gpd.read_file(shapefile_path)

    # Select the feature by ID
    print(gdf['IDREGION'].values)
    selected_feature = gdf[gdf['IDREGION'] == feature_id]

    # Check if the feature was found
    if selected_feature.empty:
        raise ValueError(f"No feature with ID {feature_id} found in the shapefile.")

    # Retrieve the geographic extent of the selected feature
    extent = list(selected_feature.total_bounds)  # returns (minx, miny, maxx, maxy)

    return extent


def clip_by_bounds(inraster='', outraster='', bounds=[]):
    ds_rst_in = gdal.Open(inraster)
    band_in = ds_rst_in.GetRasterBand(1)
    data_type = band_in.DataType
    gm = RumObject.get_geomatrix(inraster)
    pixel_size = gm[1]
    ul_x, ul_y = RumObject._world2pixel(gm, bounds[0], bounds[3])
    lr_x, lr_y = RumObject._world2pixel(gm, bounds[2], bounds[1])
    ul_x, ul_y = ul_x + 1, ul_y
    lr_x, lr_y = lr_x + 1, lr_y
    inraster_matrix = ds_rst_in.ReadAsArray()
    out_raster_matrix = inraster_matrix[ul_y:lr_y, ul_x:lr_x]
    driver = gdal.GetDriverByName('GTiff')
    dst_out = driver.Create(outraster, out_raster_matrix.shape[1], out_raster_matrix.shape[0], 1, data_type)
    dst_out.SetGeoTransform([bounds[0], pixel_size, 0, bounds[3], 0, -pixel_size])
    dst_out.SetProjection(ds_rst_in.GetProjection())
    band = dst_out.GetRasterBand(1)
    band.WriteArray(out_raster_matrix)


# date in format YYYYMMDD
def date2dekad(specific_date, frmt):
    date_p = datetime.strptime(specific_date, frmt)
    mnt = date_p.month
    day_of_the_month = date_p.day

    dekad_month = (mnt - 1) * 3
    if day_of_the_month % 10 > 0:
        dekad_day = int(day_of_the_month / 10) + 1
    else:
        dekad_day = int(day_of_the_month / 10)

    return [str(dekad_month + dekad_day).zfill(2), dekad_month + dekad_day]

def dek2date(dk, date_frmt):
    month_dk = str(int(dk/3)).zfill(2)
    if math.modf(dk/3) == .33:
        day_dk = '01'
    elif math.modf(dk/3) == .66:
        day_dk = '11'
    else:
        day_dk = '21'



##basic configurations
temp_workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
temp_workspace_meteo = temp_workspace + os.sep + 'meteo'
temp_workspace_rs = temp_workspace + os.sep + 'rs'
temp_workspace_input = temp_workspace + os.sep + 'input'
temp_workspace_output = temp_workspace + os.sep + 'output'

arable_rst = temp_workspace_input + os.sep + 'working/1003.tif'
cty_afi_rsts_input_path = temp_workspace_input + os.sep + 'copernicus_cty/MEAN_AFI'
cty_afi_working_path =  temp_workspace_input + os.sep + 'working'
arable_afi_rst = temp_workspace_input + os.sep + 'working/1003_AFI.tif'
admin_nuts2 = temp_workspace_input + os.sep + 'working/NUTS2.tif'
admin_nuts3 = temp_workspace_input + os.sep + 'working/NUTS3.tif'
admin_mapping_file_nuts2 = temp_workspace_input + os.sep + 'NUTS2_EUCORE.txt'
admin_mapping_file_nuts3 = temp_workspace_input + os.sep + 'NUTS3.txt'
admin_nuts2_shp = temp_workspace_input + os.sep + 'LEVEL_2_CLIP_2024.shp'
admin_nuts3_shp = temp_workspace_input + os.sep + 'LEVEL_3.shp'
grid_10km = temp_workspace_input + os.sep + 'EU_grid_10km_ext_clip.shp'
temp_workspace_output_rum = temp_workspace_output + os.sep + 'rum_files'
temp_workspace_output_charts = temp_workspace_output + os.sep + 'rum_charts'
resampled_netcdf = temp_workspace_input + os.sep + '/netcdf'
resampling_geotiff = temp_workspace_input + os.sep + '/geotiff'
sos_eos_base_path = temp_workspace_output + os.sep + 'sos_eos'
# fapar_resampled_nc = resampled_netcdf + os.sep + 'fapar_reampled.nc'



t_base = 4
dekad_start_days = [1, 11, 21]
max_gdd_by_crop = 10000
bin_gdd_step = 50
nuts_level = 2
fl_rum = 0
fl_clip = 0
fl_lta = 0
fl_charts = 0
# RS configurations
modis_actual_images_path = 'Y:/MO6/EUR/MODIS/IMG/ACT'
mviirs_actual_images_path = 'Y:/MO6/EUR/MVIIRS/IMG/ACT'
temp_images_ws = temp_workspace_rs + os.sep + 'orig'
modis_reference_images_path = 'Y:/MO6/EUR/MODIS/IMG/MTS'
mviirs_reference_images_path = 'Y:/MO6/EUR/MVIIRS/IMG/MTS'
modis_prefix_sensor = 'mt'
mviirs_prefix_sensor = 'it'
suffix_var = 'b'
ext = '.tif'

if sys.argv[1] == 'ALL':
    start_years = [str(yr) for yr in range(2016, 2026)]
else:
    start_years = eval(sys.argv[1])

if sys.argv[2] == 'ALL':
    end_years = [str(yr) for yr in range(2016, 2026)]
else:
    end_years = eval(sys.argv[2])

if sys.argv[3] != '#':
    fl_rum = int(sys.argv[3])

if sys.argv[4] != '#':
    fl_clip = int(sys.argv[4])

if sys.argv[5] != '#':
    fl_lta = int(sys.argv[5])

if sys.argv[6] != '#':
    fl_charts = int(sys.argv[6])

if sys.argv[7] != '#':
    if sys.argv[7] == 'ES61':
        selection_extent_str = [2770000, 1581244.8, 3290000, 1870000]  # Andalucia (ES61)
    else:
        if nuts_level == 2:
            selection_extent_str = get_feature_extent(admin_nuts2_shp, sys.argv[7])
        elif nuts_level == 3:
            selection_extent_str = get_feature_extent(admin_nuts3_shp, sys.argv[7])
    # elif sys.argv[7] == 'RO41':
    #     selection_extent_str = '[5272190.410300, 2390039.319300, 5504595.774800, 2607296.608400]'  # Sud-Vest Oltenia (RO41)
    # elif sys.argv[7] == 'ITC4':
    #     selection_extent_str = '[4203025.452700, 2396823.433200, 4433784.04610, 2613508.159800]'  # Lombardia (ITC4)
    # elif sys.argv[7] == 'FRB0':
    #     selection_extent_str = '[3568838.175900, 2619733.178000, 3808783.694000, 2905769.475000]'  # Valle de Loire (FRB0)
    # elif sys.argv[7] == 'LT02':
    #     selection_extent_str = '[5007410.627200, 3507327.587100, 5379833.751600, 3800170.443200]'  # Vidurio (LT02)
    # elif sys.argv[7] == 'TR51':
    #     selection_extent_str = '[6080013.935900, 2041199.218300, 6363304.880700, 2242044.573800]'  # Ankara (TR51)
    #                               [6080013.9122, 2041200.5338000003, 6363304.8785, 2242075.4656000007]

if sys.argv[8] != '#':
    nuts_level = int(sys.argv[8])

if sys.argv[9] != '#':
    start_day = str(sys.argv[9])

if sys.argv[10] != '#':
    start_month = str(sys.argv[10])

if sys.argv[11] != '#':
    end_day = str(sys.argv[11])

if sys.argv[12] != '#':
    end_month = str(sys.argv[12])

if sys.argv[13] != '#':
    px_perc_threshold = float(sys.argv[13])
else:
    px_perc_threshold = 0.0

if sys.argv[14] != '#':
    sos_method = int(sys.argv[14])
    
if sys.argv[15] != '#':
    crop_id = int(sys.argv[15])

if sys.argv[16] != '#':
    cross_year_season = int(sys.argv[16])


print('Temporary directories cleaning....')
# routine for cleaning the dirs
for fn, fn_resampled in zip(os.listdir(resampling_geotiff), os.listdir(resampling_geotiff + os.sep + 'resampled')):
    if os.path.isfile(os.path.join(resampling_geotiff, fn)):
        os.unlink(os.path.join(resampling_geotiff, fn))
    if os.path.isfile(os.path.join(resampling_geotiff + os.sep + 'resampled', fn_resampled)):
        os.unlink(os.path.join(resampling_geotiff + os.sep + 'resampled', fn_resampled))

for fn in os.listdir(temp_workspace_output_rum):
    if fn[:-4] == '.csv' and os.path.basename(fn) != 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv' and os.path.basename(fn) != 'LTA_RUM_DEK_' + str(sos_method) + '_' + str(crop_id):
        os.unlink(os.path.join(temp_workspace_output_rum, fn))

for fn in os.listdir(temp_workspace_input + os.sep + 'working'):
    if int(fl_clip) == 1:
        print('Deleting -> ' + str(os.path.join(temp_workspace_input + os.sep + 'working', fn)))
        os.unlink(os.path.join(temp_workspace_input + os.sep + 'working', fn))

#crop types codes
crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'grain_maize' : 1130, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}
# if there aren't creates the forlders for regional outputs

if not os.path.isdir(temp_workspace_output_rum + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7]):
    os.makedirs(temp_workspace_output_rum + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7])

if not os.path.isdir(temp_workspace_output_charts + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7]):
    os.makedirs(temp_workspace_output_charts + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7])

for yr in start_years:
    if not os.path.isdir(temp_workspace_rs + os.sep + yr):
        os.makedirs(temp_workspace_rs + os.sep + yr)
for yr in end_years:
    if not os.path.isdir(temp_workspace_rs + os.sep + yr):
        os.makedirs(temp_workspace_rs + os.sep + yr)

for fn in os.listdir(temp_workspace_output_rum):
   if fn[:3] == 'LTA' and fl_lta == 1:
        sh.move(temp_workspace_output_rum + os.sep + fn,
                 temp_workspace_output_rum + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7] + os.sep + fn)

print('Configuring script...')
print(
    'Period of analysis: ' + start_day + os.sep + start_month + ' to ' + end_day + os.sep + end_month + ' for years in ' + str(
        end_years))

if int(crop_id) != 1003:
    print('Using AFI raster -> ' + cty_afi_working_path + os.sep + 'MEANAFI_' + str(crop_id) + '.tif')
    input_afi_rst = cty_afi_rsts_input_path + os.sep + 'MEANAFI_' + str(crop_id) + '.tif'
    afi_rst = cty_afi_working_path + os.sep + 'MEANAFI_' + str(crop_id) + '.tif'
else:
    print('Using AFI raster -> ' + arable_afi_rst)
    afi_rst = arable_afi_rst
# choose the correct admin mapping file:
if nuts_level == 2:
    admin_mapping_file = admin_mapping_file_nuts2
else:
    admin_mapping_file = admin_mapping_file_nuts3

if sos_method == 0:
    sos_method_label = 'arable land'
elif sos_method == 1:
    sos_method_label = 'crop type mask'
elif sos_method == 2:
    sos_method_label = 'main crop emergence'

start_date = datetime.strptime(str(1999) + '-' + str(start_month).zfill(2) + '-' + str(start_day).zfill(2), '%Y-%m-%d')
end_date = datetime.strptime(str(1999) + '-' + str(end_month).zfill(2) + '-' + str(end_day).zfill(2), '%Y-%m-%d')

if cross_year_season == 1:
    print('Starting date the year before -> cross season computation')
    start_years = [str(int(yr) - 1) for yr in start_years]

# if start_date > end_date:
#     # devo fare partire l'anno precedente
#     start_years = [str(int(yr) - 1) for yr in start_years]

for start_year, end_year in zip(start_years, end_years):

    print('\n\n #### Processing YEAR ' + str(end_year) + ' #####\n\n')

    # print('start year -> ' + str(start_year))
    # print('end year -> ' + str(end_year))

    start_date = datetime.strptime(str(start_year) + '-' + str(start_month).zfill(2) + '-' + str(start_day), '%Y-%m-%d')
    end_date = datetime.strptime(str(end_year) + '-' + str(end_month).zfill(2) + '-' + str(end_day), '%Y-%m-%d')
    # print('start_date -> ' + str(start_date.date()))
    # print('end_date -> ' + str(end_date.date()))

    actual_s_date = start_year + start_month.zfill(2) + start_day
    actual_e_date = end_year + end_month.zfill(2) + end_day

    # print('actual_s_date -> ' + actual_s_date)
    # print('actual_e_date -> ' + actual_e_date)

    start_dekad = date2dekad(actual_s_date, '%Y%m%d')[1]
    # print('start_dekad -> ' + str(start_dekad))


    if start_year != end_year:
        # print('Start year != End year....')
        end_dekad = start_dekad + (36 - start_dekad) + date2dekad(actual_e_date, '%Y%m%d')[1]
    else:
        end_dekad = date2dekad(actual_e_date, '%Y%m%d')[1]

    months_st_year = [mn for mn in range(int(start_month), 13)]
    months_ed_year = [mn for mn in range(1, int(end_month) + 1)]

    # builds up the lists of dates representing dekads in the selected period
    dek_dates = []
    dek_dates_string = []
    if start_year != end_year:
        for month in months_st_year:
            for day in [1, 11, 21]:
                date = datetime.strptime(start_year + '-' + str(month).zfill(2) + '-' + str(day).zfill(2), '%Y-%m-%d')
                if start_date <= date <= end_date:
                    date_str = start_year + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)
                    dek_dates.append(date)
                    dek_dates_string.append(date_str)

        for month in months_ed_year:
            for day in [1, 11, 21]:
                date = datetime.strptime(end_year + '-' + str(month).zfill(2) + '-' + str(day).zfill(2), '%Y-%m-%d')
                if start_date <= date <= end_date:
                    date_str = end_year + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)
                    dek_dates.append(date)
                    dek_dates_string.append(date_str)

    else:
        months = [mn for mn in range(int(start_month), int(end_month) + 1)]
        for month in months:
            for day in [1, 11, 21]:
                date = datetime.strptime(start_year + '-' + str(month) + '-' + str(day), '%Y-%m-%d')
                if start_date <= date <= end_date:
                    date_str = start_year + '-' + str(month) + '-' + str(day)
                    dek_dates.append(date)
                    dek_dates_string.append(date_str)

    # shifting of dekads (we need to start from 1 for the time resampling)

    shifted_start_dekad = 1
    if start_dekad > 1:
        shifted_end_dekad = end_dekad - start_dekad + 1
    else:
        shifted_end_dekad = end_dekad

    # print('start_dek -> ' + str(start_dekad) + ' end_dek -> ' + str(end_dekad))
    # print('start_shifted_dek -> ' + str(shifted_start_dekad) + ' end_shifted_dek -> ' + str(shifted_end_dekad))

    dek_dates_dict = {'time': dek_dates}
    # print([str(dt.date()) for dt in dek_dates] )
    if fl_rum == 1:
        #### EXTENTS ####

        print('selection_extent -> ' + str(selection_extent_str))
        selection_extent = selection_extent_str
        # selection_extent = eval(selection_extent_str)

        print('Using Geopandas to query a local shapefile for idgrids')
        # alternative method using the grid shapefile into the input data
        gdf_10km_grid = gpd.read_file(grid_10km, bbox=tuple(selection_extent))

        # sel_gdf_10km_grid = gdf_10km_grid.cx[selection_extent[0]:selection_extent[1], selection_extent[2]:selection_extent[3]]
        idgrid_list = list(gdf_10km_grid['id_int'][:].values)
        print('grid cells selected: ' + str(len(idgrid_list)))

        print('Retrieving meteo data from DB with the following wuery...')

        db_con = oracle.connect('cgms23eur_support/_X+4+KXm30w%W,3@marsopeurp')
        db_cur = db_con.cursor()
        idgrid_10km_list = []
        print(
            "select t.day, g.X, g.Y, t.TEMPERATURE_AVG from L_WEATHER_OBS_GRID t, G_GRIDS g where t.IDGRID = g.IDGRID and g.X <= " + str(
                (selection_extent[2] + 5000)) + " and g.X >= " + str(
                (selection_extent[0] - 5000)) + " and g.Y >= " + str(
                (selection_extent[1] - 5000)) + " and g.Y <= " + str((selection_extent[3] + 5000))
            + " and t.DAY BETWEEN to_date('" + dek_dates_string[
                0] + "', 'yyyy-mm-dd' ) and to_date ('" +
            dek_dates_string[-1] + "', 'yyyy-mm-dd')")

        db_cur.execute(
            "select t.day, g.X, g.Y, t.TEMPERATURE_AVG from L_WEATHER_OBS_GRID t, G_GRIDS g where t.IDGRID = g.IDGRID and g.X <= " + str(
                (selection_extent[2] + 5000)) + " and g.X >= " + str(
                (selection_extent[0] - 5000)) + " and g.Y >= " + str(
                (selection_extent[1] - 5000)) + " and g.Y <= " + str(
                (selection_extent[3] + 5000)) + " and t.DAY BETWEEN to_date('" + dek_dates_string[
                0] + "', 'yyyy-mm-dd' ) and to_date ('" +
            dek_dates_string[-1] + "', 'yyyy-mm-dd')"
        )

        query_results = db_cur.fetchall()

        # if len(idgrid_list) > 1000:
        #     for i in range((len(idgrid_list) // 1000) + 1):
        #         idgrid_10km_list = idgrid_list[i * 1000: (i + 1) * 1000]
        #         db_cur.execute(
        #             "select t.day, g.X, g.Y, t.TEMPERATURE_AVG from L_WEATHER_OBS_GRID t, G_GRIDS g where t.IDGRID = g.IDGRID and t.IDGRID in " + str(
        #                 tuple(idgrid_10km_list)) + " and t.DAY BETWEEN to_date('" + dek_dates_string[
        #                 0] + "', 'yyyy-mm-dd' ) and to_date ('" +
        #             dek_dates_string[-1] + "', 'yyyy-mm-dd')"
        #         )
        #         if i > 0:
        #             query_results.extend(db_cur.fetchall())
        #
        #         else:
        #             query_results = db_cur.fetchall()
        #
        # else:
        #     db_cur.execute(
        #         "select t.day, g.X, g.Y, t.TEMPERATURE_AVG from L_WEATHER_OBS_GRID t, G_GRIDS g where t.IDGRID = g.IDGRID and t.IDGRID in " + str(
        #             tuple(idgrid_list)) + " and t.DAY BETWEEN to_date('" + dek_dates_string[
        #             0] + "', 'yyyy-mm-dd' ) and to_date ('" +
        #         dek_dates_string[-1] + "', 'yyyy-mm-dd')"
        #     )
        #
        #     query_results = db_cur.fetchall()
        #
        # db_cur.close()
        # db_con.close()

        results_df = pd.DataFrame(query_results)
        results_df.rename(index=str, columns={0: 'time', 1: 'x', 2: 'y', 3: 'tavg'}, inplace=True)
        results_df['x'] = results_df['x'].astype(dtype='int64')
        results_df['y'] = results_df['y'].astype(dtype='int64')
        results_df['tavg'] = results_df['tavg'].astype(dtype='float32')
        # print(results_df.head())
        # print(results_df)
        print('Data retrieved...')

        extent = [results_df['x'].min(), results_df['y'].min(), results_df['x'].max(), results_df['y'].max()]
        multi_index_results_df = results_df.set_index(['time', 'y', 'x'])

        print('Building temperatures dataset...')
        ds_tavg = multi_index_results_df.to_xarray()
        del multi_index_results_df
        del results_df
        gc.collect()

        df_dekads = pd.DataFrame.from_dict(dek_dates_dict)

        ds_tavg['tavg'] = xr.apply_ufunc(np.where, ds_tavg.tavg > t_base, ds_tavg.tavg.data - t_base, 0.,
                                         dask='allowed')
        ds_tavg['dekads'] = ("time", np.searchsorted(df_dekads['time'], ds_tavg["time"], side='right'))

        print('##### START OF DATA PRE-PROCESSING ######')
        print('##### dataset TAVG ######')
        # print(ds_tavg)
        print('Aggregating temperature every dekad (sum) - temporal resampling')
        # aggregates temperature every dekad (sum) - temporal resampling

        ds_tavg_dekadal_aggr = ds_tavg['tavg'].groupby(ds_tavg["dekads"]).sum()

        ds_tavg.close()

        # calculating the thermal sum along a period (in dekads)
        print('Calculating the thermal sum along a period (in dekads)...')
        ds_tavg_seldek = ds_tavg_dekadal_aggr.sel(dekads=slice(shifted_start_dekad, shifted_end_dekad))

        ds_tavg_sum = ds_tavg_seldek.cumulative(dim='dekads').sum()

        # resampling x,y to fit the RS raster resolution
        # set the CRS
        print('Setting CRS ...')
        ds_tavg_sum.rio.write_crs(3035, inplace=True)
        ds_tavg_sum.rio.set_spatial_dims(x_dim='x', y_dim='y', inplace=True)
        ds_tavg_sum.rio.write_coordinate_system(inplace=True)
        ds_tavg_sum.rio.write_transform(ds_tavg_sum.rio.transform(recalc=True), inplace=True)

        print('Resampling x,y to fit the RS raster resolution...')

        scale_factor = 20
        new_width = ds_tavg_sum.rio.width * scale_factor
        new_height = ds_tavg_sum.rio.height * scale_factor
        print('New width / height : ' + str(new_width) + ' ' + str(new_height))
        # OLD method, no more used to load a chunked dataset from the disk (larger extents)
        # ds_tavg_sum_resampled = ds_tavg_sum.rio.reproject(
        #     ds_tavg_sum.rio.crs,
        #     shape=(new_height, new_width),
        #     resampling=Resampling.max,
        # )

        print('Saves the dataset as a series of dekads geotiffs and performs resampling.')
        # Saves the dataset as a series of dekads geotiffs and performs resampling.
        for dk in range(1, shifted_end_dekad + 1):
            da_dek = ds_tavg_sum.sel(dekads=dk).compute()
            da_dek.rio.to_raster(resampling_geotiff + os.sep + 'tsum_dekad_' + str(dk).zfill(2) + '.tif')

            with rasterio.open(resampling_geotiff + os.sep + 'tsum_dekad_' + str(dk).zfill(2) + '.tif') as geodst:
                # resample data to target shape
                data = geodst.read(
                    out_shape=(
                        geodst.count,
                        int(new_height),
                        int(new_width)
                    ),
                    resampling=Resampling.average
                )
                transform = geodst.transform * geodst.transform.scale(
                    (geodst.width / data.shape[-1]),
                    (geodst.height / data.shape[-2])
                )
                ## Write outputs
                # set properties for output
                dst_kwargs = geodst.meta.copy()
                dst_kwargs.update(
                    {
                        "crs": geodst.crs,
                        "transform": transform,
                        "width": data.shape[-1],
                        "height": data.shape[-2],
                        "nodata": 0,
                    }
                )

                with rasterio.open(
                        resampling_geotiff + os.sep + 'resampled/tsum_dekad_' + str(dk).zfill(2) + '_temp.tif', "w",
                        **dst_kwargs) as dst:
                    # iterate through bands
                    for i in range(data.shape[0]):
                        dst.write(data[i].astype(rasterio.float32), i + 1)
                    dst.close()
                    sh.copy2(resampling_geotiff + os.sep + 'resampled/tsum_dekad_' + str(dk).zfill(2) + '_temp.tif',
                             resampling_geotiff + os.sep + 'resampled/tsum_dekad_' + str(dk).zfill(2) + '.tif')
                    os.remove(resampling_geotiff + os.sep + 'resampled/tsum_dekad_' + str(dk).zfill(2) + '_temp.tif')
                geodst.close()

        print('Rebuild time dimension based on the dekads starting dates...')
        # Rebuild dims
        d = pd.to_datetime(dek_dates_string, format='%Y-%m-%d')
        # Create variable used for time axis
        time_var = xr.Variable('time', d)

        print('Concatenating resampled TSUM geotiffs to compose a new datset')
        # open a new dataset chunked
        geotiff_list = [str(resampling_geotiff + os.sep + 'resampled/' + img) for img in
                        sorted(os.listdir(resampling_geotiff + os.sep + 'resampled'))]
        # print(geotiff_list)
        ds_tavg_sum_resampled = xr.concat(
            [rioxarray.open_rasterio(i, chunks={'x': 'auto', 'y': 'auto'}) for i in geotiff_list],
            dim=time_var)

        print('Adding dekads as dim to be compliant with tts dataset')
        # Adding dekads as dim to be compliant with tts dataset
        dekaks_var = xr.Variable('dekads', [dk for dk in range(shifted_start_dekad, shifted_end_dekad + 1)])
        ds_tavg_sum_resampled = ds_tavg_sum_resampled.expand_dims(dekads=dekaks_var)
        ds_tavg_sum_resampled = ds_tavg_sum_resampled.to_dataset("band")
        ds_tavg_sum_resampled = ds_tavg_sum_resampled.rename({1: 'tsum'})

        # print('\n##### TSUM DATASET BEFORE RESAMPLING ####\n')
        # print(ds_tavg_sum)
        # print('\n##### TSUM DATASET AFTER RESAMPLING ####\n')
        # print(ds_tavg_sum_resampled)

        del ds_tavg_sum
        gc.collect()
        # Clean some outlayers? can't remember why I put this...
        ds_tavg_sum_resampled['tsum'] = xr.apply_ufunc(np.where, ds_tavg_sum_resampled.tsum < 50000,
                                                       ds_tavg_sum_resampled.tsum, 0., dask='allowed')

        #
        ds_tavg_sum_chunked = ds_tavg_sum_resampled.chunk({'x': 500, 'y': 500, 'dekads': 1, 'time': 1})
        # print('Plotting thermal sum at dekads...')
        #
        # for dk in range(shifted_start_dekad, shifted_end_dekad + 1):
        #     # print(str(dk) + ' str ' + dek_dates_string[dk - 1])
        #     dekad_date = dek_dates_string[dk - 1]
        #     ds_tavg_sum_resampled.tavg.sel(dekads=dk).sel(time=dekad_date).plot()
        #     plt.title('GDD at dekad ' + str(dk) + '\nDekad start date: ' + dekad_date + ' / T_base: ' + str(t_base))
        #     plt.xlabel('X')
        #     plt.ylabel('Y')
        #     plt.savefig(temp_workspace_meteo + os.sep + str(end_years[-1]) + '_tsum_dekad_' + str(dk).zfill(2) + '.png')
        #     plt.close()
        ds_tavg_sum_resampled.close()
        del ds_tavg_sum_resampled
        gc.collect()
        # print(ds_tavg_sum_chunked)

        print('#### Remote sensing preprocessing #####')
        #### Remote sensing preprocessing
        print('Cropping original images on the following extent: ')
        test_extent = [extent[0] - 5000, extent[1] - 5000, extent[2] + 5000, extent[3] + 5000]
        print(str(test_extent))
        print('fl_clip -> ' + str(fl_clip))
        if fl_clip == 1:
            print(start_year, end_year)
            if int(start_year) == int(end_year) and int(start_year) < 2018:
                for img in os.listdir(modis_actual_images_path + os.sep + start_year + os.sep + 'CL'):
                    if img[-9:] == 'FPRCL.tif':
                        if not os.path.isdir(temp_workspace_rs + os.sep + start_year):
                            os.makedirs(temp_workspace_rs + os.sep + start_year)
                        # print(
                            # 'Cropping ' + modis_actual_images_path + os.sep + start_year + os.sep + 'CL' + os.sep + img + ' to ' + temp_workspace_rs + os.sep + start_year + os.sep + img)
                        clip_by_bounds(modis_actual_images_path + os.sep + start_year + os.sep + 'CL' + os.sep + img,
                                       temp_workspace_rs + os.sep + start_year + os.sep + img, test_extent)
            elif int(start_year) == int(end_year) and int(start_year) >= 2018:
                for img in os.listdir(mviirs_actual_images_path + os.sep + start_year + os.sep + 'CL'):
                    if img[-9:] == 'FPRCL.tif':
                        if not os.path.isdir(temp_workspace_rs + os.sep + start_year):
                            os.makedirs(temp_workspace_rs + os.sep + start_year)
                        # print(
                        #     'Cropping ' + mviirs_actual_images_path + os.sep + start_year + os.sep + 'CL' + os.sep + img + ' to ' + temp_workspace_rs + os.sep + start_year + os.sep + img)
                        clip_by_bounds(mviirs_actual_images_path + os.sep + start_year + os.sep + 'CL' + os.sep + img,
                                       temp_workspace_rs + os.sep + start_year + os.sep + img, test_extent)
            else:
                for yr in (start_year, end_year):
                    if int(yr) >= 2018:
                        for img in os.listdir(mviirs_actual_images_path + os.sep + yr + os.sep + 'CL'):
                            if img[-9:] == 'FPRCL.tif':
                                if not os.path.isdir(temp_workspace_rs + os.sep + yr):
                                    os.makedirs(temp_workspace_rs + os.sep + yr)
                                # print(
                                #     'Cropping ' + mviirs_actual_images_path + os.sep + yr + os.sep + 'CL' + os.sep + img + ' to ' + temp_workspace_rs + os.sep + yr + os.sep + img)
                                clip_by_bounds(mviirs_actual_images_path + os.sep + yr + os.sep + 'CL' + os.sep + img,
                                               temp_workspace_rs + os.sep + yr + os.sep + img, test_extent)
                    else:
                        for img in os.listdir(modis_actual_images_path + os.sep + yr + os.sep + 'CL'):
                            if img[-9:] == 'FPRCL.tif':
                                if not os.path.isdir(temp_workspace_rs + os.sep + yr):
                                    os.makedirs(temp_workspace_rs + os.sep + yr)
                                # print(
                                #     'Cropping ' + modis_actual_images_path + os.sep + yr + os.sep + 'CL' + os.sep + img + ' to ' + temp_workspace_rs + os.sep + yr + os.sep + img)
                                clip_by_bounds(modis_actual_images_path + os.sep + yr + os.sep + 'CL' + os.sep + img,
                                               temp_workspace_rs + os.sep + yr + os.sep + img, test_extent)

            # for img in os.listdir(temp_workspace_input):
            for img in (afi_rst, admin_nuts2, admin_nuts3):
                # if img in (afi_rst, admin_nuts2, admin_nuts3):
                fn = os.path.basename(img)
                # print(
                #     'Cropping ' + temp_workspace_input + os.sep + fn + ' to ' + temp_workspace_input + os.sep + 'working' + os.sep + fn)

                clip_by_bounds(temp_workspace_input + os.sep + fn,
                               temp_workspace_input + os.sep + 'working' + os.sep + fn, test_extent)

        print('Makes a dataset from rasters')
        print('Load in and concatenate all individual GeoTIFFs...')
        # Makes a dataset from rasters
        # Load in and concatenate all individual GeoTIFFs
        geotiff_list = []
        if start_year == end_year:
            path_imgs = temp_workspace_rs + os.sep + start_year
            print(len(os.listdir(path_imgs)))
            for img in os.listdir(path_imgs):
                if os.path.isfile(path_imgs + os.sep + img):
                    if start_dekad <= int(img[4:6]) <= end_dekad:
                        geotiff_list.append(path_imgs + os.sep + img)

        else:
            for yr in range(int(start_year), int(end_year) + 1):
                path_imgs = temp_workspace_rs + os.sep + str(yr)
                for img in os.listdir(path_imgs):
                    if os.path.isfile(path_imgs + os.sep + img):
                        if int(start_year[2:] + str(date2dekad(actual_s_date, '%Y%m%d')[0])) <= int(img[2:6]) <= int(
                                end_year[2:] + str(date2dekad(actual_e_date, '%Y%m%d')[0])):
                            geotiff_list.append(path_imgs + os.sep + img)
        # print(len(geotiff_list))
        # geotiffs_da = xr.concat([rioxarray.open_rasterio(i, chunks={'x': 'auto', 'y': 'auto'}) for i in geotiff_list],
        #                         dim=time_var)
        geotiffs_da = xr.concat([rioxarray.open_rasterio(i) for i in geotiff_list],
                                dim=time_var)
        # print(geotiffs_da)
        print('Adding dekads as dim to be compliant with tts dataset')
        # Adding dekads as dim to be compliant with tts dataset
        dekaks_var = xr.Variable('dekads', [dk for dk in range(shifted_start_dekad, shifted_end_dekad + 1)])
        geotiffs_da = geotiffs_da.expand_dims(dekads=dekaks_var)

        geotiffs_ds = geotiffs_da.to_dataset("band")
        # print(geotiffs_ds)
        geotiffs_ds = geotiffs_ds.rename({1: 'fAPAR'})

        # reload from NETCDF
        geotiffs_ds_chunked = geotiffs_ds.chunk(chunks={'x': 'auto', 'y': 'auto', 'dekads': 1, 'time': 1})
        print('Returns the original fAPAR values, NaN for flagged pixels...')

        # Returns the original fAPAR values, NaN for flagged pixels
        geotiffs_ds_chunked['fAPAR'] = xr.apply_ufunc(np.where, geotiffs_ds_chunked.fAPAR <= 250,
                                                      geotiffs_ds_chunked.fAPAR * 0.01, np.nan,
                                                      dask='allowed')
        geotiffs_da.close()
        geotiffs_ds.close()
        del geotiffs_da
        del geotiffs_ds

        gc.collect()
        # print('Plotting fAPAR data per dekads....')
        # for dk in range(shifted_start_dekad, shifted_end_dekad + 1):
        #     dekad_date = dek_dates_string[dk - 1]
        #     geotiffs_ds.fAPAR.sel(dekads=dk).sel(time=dekad_date).plot(cmap='RdYlGn')
        #     plt.title('fAPAR at dekad ' + str(dk) + '\nDekad start date: ' + dekad_date)
        #     plt.xlabel('X')
        #     plt.ylabel('Y')
        #     plt.savefig(temp_workspace_rs + os.sep + 'charts/fAPAR_ds_' + str(end_years[-1]) + str(dk).zfill(2) + '.png')
        #     plt.close()

        print('Merging of the two datasets TSUM and fAPAR and reformat of dims and var names')
        # Merging of the two datasets TSUM and fAPAR and reformat of dims and var names

        tts_input_ds = xr.combine_by_coords([ds_tavg_sum_chunked, geotiffs_ds_chunked], combine_attrs='override')

        geotiffs_ds_chunked.close()
        del geotiffs_ds_chunked
        gc.collect()

        tts_input_ds = tts_input_ds.transpose('time', 'dekads', 'y', 'x')
        tts_input_ds = tts_input_ds.rename_vars({'fAPAR': 'fapar'})

        # print('Plotting combined charts for fAPAR and GDD per dekad')
        # for dk in range(shifted_start_dekad, shifted_end_dekad + 1):
        #     dekad_date = dek_dates_string[dk - 1]
        #     nrows, ncols = 1, 2
        #     dx, dy = 3, 2
        #     figsize = plt.figaspect(float(dy * nrows) / float(dx * ncols))
        #     fig, axes = plt.subplots(nrows, ncols, figsize=figsize)
        #     axes[0].set_box_aspect(1)
        #     axes[1].set_box_aspect(1)
        #     tts_input_ds.fapar.sel(dekads=dk).sel(time=dekad_date).plot(cmap='RdYlGn', ax=axes[0],
        #                                                                 levels=[0., 0.2, 0.4, 0.6, 0.8, 1.])
        #     tts_input_ds.tsum.sel(dekads=dk).sel(time=dekad_date).plot(cmap='inferno', ax=axes[1],
        #                                                                levels=[x for x in range(0, 5000, 200)])
        #     axes[0].set_title('fAPAR at dekad ' + str(dk) + '\nDekad start date: ' + dekad_date)
        #     axes[1].set_title('GDD at dekad ' + str(dk) + '\nDekad start date: ' + dekad_date + ' / T_base: ' + str(t_base))
        #     axes[0].set_xlabel('X')
        #     axes[1].set_xlabel('X')
        #     axes[0].set_ylabel('Y')
        #     axes[1].set_ylabel('Y')
        #
        #     plt.suptitle('fAPAR vs TSUM')
        #     plt.savefig(temp_workspace + os.sep + 'combined/fapar_w_gdd_tts_' + str(end_years[-1]) + '_' + str(dk).zfill(2) + '.png')
        #     plt.close()
        print('Creates masks from landcovers and administrative boudaries')
        # creates masks from landcovers and administrative boudaries

        # da_afi = rioxarray.open_rasterio(arable_afi_rst, band_as_variable=True)
        da_afi = rioxarray.open_rasterio(afi_rst)
        da_admin_nuts2 = rioxarray.open_rasterio(admin_nuts2)
        da_admin_nuts3 = rioxarray.open_rasterio(admin_nuts3)

        if nuts_level == 3:
            idregion_array = np.unique(da_admin_nuts3.sel(band=1).data.flatten())
        else:
            idregion_array = np.unique(da_admin_nuts2.sel(band=1).data.flatten())

        idregion_idx_list = list(idregion_array)

        if 0 in idregion_idx_list:
            idregion_idx_list.remove(0)

        # print('idregion_idx_list -> ' + str(idregion_idx_list))
        df_idreegion_map = pd.read_csv(admin_mapping_file, sep=';')

        idregion_list = []

        for idx in idregion_idx_list:
            if len(df_idreegion_map[df_idreegion_map.LUT_ID == idx]['IDREGION'].values) > 0:
                idregion_code = df_idreegion_map[df_idreegion_map.LUT_ID == idx].iloc[0]['IDREGION']
                # print(idregion_code)
                # if idregion_code[:4] == sys.argv[7]:
                idregion_list.append(idregion_code)
        print('Idregion list : ' + str(idregion_list))
        print('Adds masks to the tts dataset')
        # adds masks to the tts dataset
        # print(da_afi)
        # print(tts_input_ds)
        tts_input_ds.coords['afi_mask'] = (('y', 'x'), np.flip(da_afi.sel(band=1).data, axis=0))
        if nuts_level == 2:
            tts_input_ds.coords['nuts_mask'] = (('y', 'x'), np.flip(da_admin_nuts2.sel(band=1).data, axis=0))
        else:
            tts_input_ds.coords['nuts_mask'] = (('y', 'x'), np.flip(da_admin_nuts3.sel(band=1).data, axis=0))

        # print(tts_input_ds)

        # ##### END of PREPROCESSING
        print('##### END of DATA PRE-PROCESSING ######\n\n\n\n')
        print('##### START OF DATA PROCESSING ######')
        # ###### START OF PROCESSING DATA
        print('Loop the dataset with the last dekad for the period of interest and then merging in the others')
        # AIM: charting FAPAR vs GDD bins at dekad n for a specific NUTS on arable land (RUM calculation)
        bins_list = [bn for bn in range(bin_gdd_step, max_gdd_by_crop, bin_gdd_step)]
        bins_var = xr.Variable('bins', bins_list)

        # Initialise the dataset with the last dekad for the period of interest and then loop into the others
        print('Date for dekad (last) ' + str(shifted_end_dekad) + ': ' + dek_dates_string[shifted_end_dekad - 1])

        da_fapar_vs_bins = xr.concat(
            [tts_input_ds.fapar.sel(dekads=shifted_end_dekad, time=dek_dates_string[shifted_end_dekad - 1]).where(
                tts_input_ds.tsum.sel(dekads=shifted_end_dekad,
                                      time=dek_dates_string[shifted_end_dekad - 1]) >= bin_gdd)
                for
                bin_gdd in bins_list],
            dim=bins_var)

        ds_fapar_vs_bins = da_fapar_vs_bins.to_dataset()

        print(
            'Loops the reverse sorting to impose the updating of fapar value with the first appeared at that dekad\nand updates values for the specific GGD bin')
        # loops the reverse sorting to impose the updating of fapar value with the first appeared at that dekad \
        # and updates values for the specific GGD bin

        for dk in reversed(range(shifted_start_dekad, shifted_end_dekad)):
            dekad_date = dek_dates_string[dk - 1]
            # print('Date for dekad  ' + str(dk) + ': ' + dek_dates_string[dk - 1])
            da_fapar_vs_bins_temp = xr.concat([tts_input_ds.fapar.sel(dekads=dk, time=dekad_date).where(
                tts_input_ds.tsum.sel(dekads=dk, time=dekad_date) >= bin_gdd) for bin_gdd in bins_list], dim=bins_var)

            ds_fapar_vs_bins_temp = da_fapar_vs_bins_temp.to_dataset()

            ds_fapar_vs_bins["fapar"] = xr.apply_ufunc(np.where, ds_fapar_vs_bins_temp.fapar >= 0.,
                                                       ds_fapar_vs_bins_temp.fapar,
                                                       ds_fapar_vs_bins.fapar, dask='allowed')
            da_fapar_vs_bins_temp.close()
            print('########## dekad ' + str(dk) + ' #############')

        print(ds_fapar_vs_bins)

        # print('Plotting the fPARAr per GDD bin')
        # for bin_gdd in bins_list:
        #     ds_fapar_vs_bins.fapar.sel(bins=bin_gdd).plot(levels=[0., 0.2, 0.4, 0.6, 0.8, 1.], cmap='RdYlGn')
        #     plt.title('GDD bin: ' + str(bin_gdd) + '\nMask: arable land')
        #     plt.savefig(temp_workspace_output + os.sep + str(bin_gdd).zfill(4) + '_' + start_year + str(start_dekad) + '_' + end_year + str(end_dekad) + '_fAPAR_vs_GDD.png')
        #     plt.close()
        # export a geotiff to test the number of fpar pixels
        # ds_fapar_vs_bins.fapar.sel(bins=50).rio.to_raster(resampled_netcdf + os.sep + 'test0.tif')
        # Calculates the weighted fpar (with afi)
        ds_fapar_vs_bins["fapar"] = xr.apply_ufunc(np.where, (ds_fapar_vs_bins.afi_mask > 0) & (
                ds_fapar_vs_bins.afi_mask <= 100),
                                                   ds_fapar_vs_bins.fapar * ds_fapar_vs_bins.afi_mask, np.nan,
                                                   dask='allowed')

        print('Export the results for fAPAR vs GDD BINs  into the RUM file')

        # export a geotiff to test the number of fpar pixels
        # ds_fapar_vs_bins.fapar.sel(bins=50).rio.to_raster(resampled_netcdf + os.sep + 'test1.tif')
        # ds_fapar_vs_bins.afi_mask.rio.to_raster(resampled_netcdf + os.sep + 'afi.tif')

        ### Export the results for fAPAR vs GDD BINs  into the RUM file
        values_dict = {'IDREGION': [], 'BIN': [], 'RUM': [], 'COVER': [], 'PX_COUNT': [], 'PX_PERC': []}
        i = 0
        if nuts_level == 2:
            gpdf = gpd.read_file(admin_nuts2_shp, bbox=tuple(test_extent))
        else:
            gpdf = gpd.read_file(admin_nuts3_shp, bbox=tuple(test_extent))
        print(gpdf['IDREGION'].values)

        for idreg, idreg_name in zip(idregion_idx_list, idregion_list):
            # print('Calculating rum fpar per BIN for idregion = ' + str(idreg_name) + '\n ' + str(i) + '/' + str(
            #     len(idregion_list)))
            # print('IDREG = ' + str(idreg))
            if idreg_name in gpdf['IDREGION'].values and idreg_name[:4] == sys.argv[7]:
                region_extent_df = gpdf[gpdf['IDREGION'] == idreg_name].geometry.bounds
                region_extent = region_extent_df.values[0]
                # print('CRS = ' + str(ds_fapar_vs_bins.rio.crs))
                # print('Calculated extent for ' + str(idreg_name) + ' = ' + str(region_extent))
                # region_extent_buffered = [region_extent[0] - 5000, region_extent[1] - 5000, region_extent[2] + 5000,
                #                           region_extent[3] + 5000]

                print('Calculated extent for ' + str(idreg_name) + ' = ' + str(region_extent))
                ds_fapar_bins_clipped = ds_fapar_vs_bins.rio.clip_box(minx=int(region_extent[0]),
                                                                      miny=int(region_extent[3]),
                                                                      maxx=int(region_extent[2]),
                                                                      maxy=int(region_extent[1]), auto_expand=True,
                                                                      crs='EPSG:3035')

                # ds_fapar_bins_clipped = ds_fapar_vs_bins.fapar.sel(x=slice(region_extent_buffered[0], region_extent_buffered[2]), y=slice(region_extent_buffered[1], region_extent_buffered[3]), drop=True)
                # print(ds_fapar_bins_clipped)
                print('Dataset fapar vs bin clipped on region extent -> loading in RAM...')
                ds_fapar_bins_clipped_ram = ds_fapar_bins_clipped.copy().compute().persist()

                print('Calculating maximum number of cover AFI within the region')
                # mask_fapar_nan = np.isfinite(ds_fapar_input_clipped_ram.sel(bins=50)
                mask_afi = np.isfinite(
                    ds_fapar_bins_clipped_ram.afi_mask.where(ds_fapar_bins_clipped_ram.nuts_mask == idreg).where(
                        ds_fapar_bins_clipped_ram.afi_mask > 0).where(
                        ds_fapar_bins_clipped_ram.afi_mask <= 100).where(
                        ds_fapar_bins_clipped_ram.fapar.sel(bins=50) >= 0.).data)
                regional_afi_pxs_total_number = np.size(
                    ds_fapar_bins_clipped_ram.afi_mask.data[mask_afi].flatten())
                print('Total afi pixel number for region ' + idreg_name + ': ' + str(regional_afi_pxs_total_number))

                for bin_gdd in bins_list:

                    fapar_pxs_count = ds_fapar_bins_clipped_ram.fapar.sel(
                        bins=bin_gdd).where(
                        ds_fapar_bins_clipped_ram.nuts_mask == idreg).data.flatten().size - np.count_nonzero(
                        np.isnan(ds_fapar_bins_clipped_ram.fapar.sel(
                            bins=bin_gdd).where(ds_fapar_bins_clipped_ram.nuts_mask == idreg).data.flatten()))

                    mask_array = np.isfinite(ds_fapar_bins_clipped_ram.fapar.sel(
                        bins=bin_gdd).where(ds_fapar_bins_clipped_ram.nuts_mask == idreg).data)

                    if fapar_pxs_count > 0:

                        # Check if the afi pixels count is equal to fapar one
                        flat_mask_array = mask_array.flatten()
                        afi_pxs_count = np.size(
                            ds_fapar_bins_clipped_ram.afi_mask.data.flatten()[flat_mask_array])

                        fapar_pxs_weighted_sum = np.nansum(ds_fapar_bins_clipped_ram.fapar.sel(
                            bins=bin_gdd).where(ds_fapar_bins_clipped_ram.nuts_mask == idreg).data.flatten())

                        afi_pxs_sum = np.nansum(ds_fapar_bins_clipped_ram.afi_mask.data[mask_array].flatten())

                        rum_value = fapar_pxs_weighted_sum / afi_pxs_sum
                        afi_pxs_percentage = afi_pxs_count / regional_afi_pxs_total_number
                        # print('IDREGION : ' + idreg_name + ' BIN = ' + str(bin_gdd))
                        # print('fapar pixels # ' + str(fapar_pxs_count) + ' - afi pixels # ' + str(afi_pxs_count))
                        # print('fapar_pxs_weighted_sum / afi_pxs_sum = ' + str(fapar_pxs_weighted_sum) + '/' + str(
                        #      afi_pxs_sum) + ' = ' + str(rum_value))

                        if rum_value > 0:
                            values_dict["IDREGION"].append(idreg_name)
                            values_dict['BIN'].append(bin_gdd)
                            values_dict['RUM'].append(rum_value)
                            values_dict['COVER'].append(1003)
                            values_dict['PX_COUNT'].append(fapar_pxs_count)
                            values_dict['PX_PERC'].append(afi_pxs_percentage)
                i += 1
                ds_fapar_bins_clipped_ram.close()

        rum_gdd_df = pd.DataFrame.from_dict(values_dict)
        rum_gdd_df.dropna(inplace=True)
        rum_gdd_df.to_csv(
            temp_workspace_output + os.sep + 'rum_files/' + str(end_year) + str(
                date2dekad(actual_e_date, '%Y%m%d')[0]).zfill(
                2) + '_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv')
        del gpdf
        del rum_gdd_df
        ds_fapar_vs_bins.close()
        # gc.collect()

        print('Calculating RUM for fAPAR based on timeline and arable land')
        # Calculates RUM for fAPAR based on timeline and arable land
        # Masking
        ds_fapar_input = tts_input_ds.drop_vars(['tsum'])

        ds_fapar_input["fapar"] = xr.apply_ufunc(np.where,
                                                 (ds_fapar_input.afi_mask > 0) & (
                                                         ds_fapar_input.afi_mask <= 100),
                                                 ds_fapar_input.fapar * ds_fapar_input.afi_mask, np.nan,
                                                 dask='allowed')

        # ds_fapar_input = ds_fapar_input.compute()
        print('Export the results fAPAR RUM values per dekad into a file')
        ### Export a RUM file per dekad
        values_dict = {'IDREGION': [], 'RUM': [], 'COVER': [], 'DEKAD': [], 'DATE': []}
        i = 0
        if nuts_level == 2:
            gpdf = gpd.read_file(admin_nuts2_shp, bbox=tuple(test_extent))
        else:
            gpdf = gpd.read_file(admin_nuts3_shp, bbox=tuple(test_extent))

        print(gpdf['IDREGION'].values)
        for idreg, idreg_name in zip(idregion_idx_list, idregion_list):
            print('Calculating rum fpar per dekads for idregion = ' + str(idreg_name) + '\n ' + str(i) + '/' + str(
                len(idregion_list)))

            if idreg_name in gpdf['IDREGION'].values and idreg_name[:4] == sys.argv[7]:

                region_extent_df = gpdf[gpdf['IDREGION'] == idreg_name].geometry.bounds
                region_extent = region_extent_df.values[0]
                # print('Calculated extent for ' + str(idreg_name) + ' = ' + str(region_extent))
                # region_extent_buffered = [region_extent[0] - 5000, region_extent[1] - 5000, region_extent[2] + 5000,
                #                           region_extent[3] + 5000]

                print('Calculated extent for ' + str(idreg_name) + ' = ' + str(region_extent))
                ds_fapar_input_clipped = ds_fapar_input.rio.clip_box(minx=int(region_extent[0]),
                                                                     miny=int(region_extent[3]),
                                                                     maxx=int(region_extent[2]),
                                                                     maxy=int(region_extent[1]), auto_expand=True,
                                                                     crs='EPSG:3035')
                # ds_fapar_input_clipped = ds_fapar_input.fapar.sel(x=slice(region_extent_buffered[0], region_extent_buffered[2]), y=slice(region_extent_buffered[1], region_extent_buffered[3]), drop=True)

                # print(ds_fapar_input_clipped)
                ds_fapar_input_clipped_ram = ds_fapar_input_clipped.copy().compute().persist()

                for dt, dk in zip(dek_dates_string, range(shifted_start_dekad, shifted_end_dekad + 1)):

                    fapar_pxs_count = ds_fapar_input_clipped_ram.fapar.sel(
                        time=dt, dekads=dk).where(
                        ds_fapar_input_clipped_ram.nuts_mask == idreg).data.flatten().size - np.count_nonzero(
                        np.isnan(
                            ds_fapar_input_clipped_ram.fapar.sel(
                                time=dt, dekads=dk).where(
                                ds_fapar_input_clipped_ram.nuts_mask == idreg).data.flatten()))

                    mask_array = np.isfinite(ds_fapar_input_clipped_ram.fapar.sel(time=dt, dekads=dk
                                                                                  ).where(
                        ds_fapar_input_clipped_ram.nuts_mask == idreg).data)

                    if fapar_pxs_count > 0:
                        flat_mask_array = mask_array.flatten()
                        afi_pxs_count = np.size(
                            ds_fapar_input_clipped_ram.afi_mask.data.flatten()[flat_mask_array])

                        fapar_pxs_weighted_sum = np.nansum(ds_fapar_input_clipped_ram.fapar.sel(
                            time=dt, dekads=dk).where(ds_fapar_input_clipped_ram.nuts_mask == idreg).data.flatten())

                        afi_pxs_sum = np.nansum(ds_fapar_input_clipped_ram.afi_mask.data[mask_array].flatten())

                        rum_value = fapar_pxs_weighted_sum / afi_pxs_sum

                        # print('IDREGION : ' + idreg_name + ' DEK = ' + str(dk))
                        # print('fapar pixels # ' + str(fapar_pxs_count) + ' - afi pixels # ' + str(afi_pxs_count))
                        # print('fapar_pxs_weighted_sum / afi_pxs_sum = ' + str(fapar_pxs_weighted_sum) + '/' + str(
                        #     afi_pxs_sum) + ' = ' + str(rum_value))
                        # print(dt, str(date2dekad(dt, '%Y-%m-%d')[0]))

                        real_dekad = str(date2dekad(dt, '%Y-%m-%d')[0])

                        if rum_value > 0:
                            values_dict["IDREGION"].append(idreg_name)
                            values_dict['DATE'].append(dt)
                            values_dict['DEKAD'].append(real_dekad)
                            values_dict['RUM'].append(rum_value)
                            values_dict['COVER'].append(1003)
                i += 1
                ds_fapar_input_clipped_ram.close()

        rum_dek_df = pd.DataFrame.from_dict(values_dict)
        rum_dek_df.dropna(inplace=True)
        rum_dek_df.to_csv(
            temp_workspace_output + os.sep + 'rum_files/' + str(end_year) + str(
                date2dekad(actual_e_date, '%Y%m%d')[0]).zfill(
                2) + '_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv')
        del gpdf
        del rum_dek_df
        gc.collect()

rum_gdd_dfs = []
rum_dek_dfs = []

end_date = sorted(end_years)[-1] + end_month + end_day
for st_yr, ed_yr in zip(start_years, end_years):
    for csv_fn in os.listdir(temp_workspace_output + os.sep + 'rum_files'):
        if csv_fn[:4] == ed_yr and csv_fn[-19:] == '_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv':
            rum_gdd_df = pd.read_csv(temp_workspace_output + os.sep + 'rum_files' + os.sep + csv_fn)
            rum_gdd_dfs.append(rum_gdd_df)
        elif csv_fn[:4] == ed_yr and csv_fn[-19:] == '_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv':
            rum_dek_df = pd.read_csv(temp_workspace_output + os.sep + 'rum_files' + os.sep + csv_fn)
            rum_dek_dfs.append(rum_dek_df)

if fl_lta == 1:
    print('### Calculating LTA....')
    # Builds up the LTA GDD rum file for the period of interest:
    # 1. it loops into the rum GDD generated
    # 2. it builds up a single file and
    # 3. calculate a new file with the long term average for the idregion per bin
    if os.path.isfile(temp_workspace_output_rum + os.sep + 'LTA_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv'):
        os.unlink(temp_workspace_output_rum + os.sep + 'LTA_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv')
    if os.path.isfile(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv'):
        os.unlink(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv')
    # concatenate the dataframe
    tdfs = []

    for fn in os.listdir(temp_workspace_output_rum):
        if fn[-14:] == 'GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv':
            df = pd.read_csv(temp_workspace_output_rum + os.sep + fn)
            tdfs.append(df)
    gdd_df = pd.concat(tdfs)
    gdd_df.drop(columns=['PX_COUNT', 'COVER', 'Unnamed: 0'], inplace=True)
    lta_df = gdd_df.groupby(['IDREGION', 'BIN']).mean().reset_index()
    lta_df.to_csv(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv')

    tdfs = []
    for fn in os.listdir(temp_workspace_output_rum):
        if fn[-14:] == 'DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv':
            df = pd.read_csv(temp_workspace_output_rum + os.sep + fn)
            df.drop(columns=['Unnamed: 0'], inplace=True)
            tdfs.append(df)

    dek_df = pd.concat(tdfs)
    # dek_df.drop(columns=['Unnamed: 0.1'], inplace=True)
    dek_df.dropna(inplace=True)
    # print(dek_df)
    date_series = dek_df['DATE']


    # print(date_series.head())
    def new_date(a):

        for dek_date in dek_dates_string:
            # print('Se questo: ' + a[5:] + ' == ' + dek_date[5:])
            # print(str(a))
            if a[5:] == dek_date[5:]:
                return dek_date[:5] + a[5:]


    new_date_series = date_series.apply(new_date)
    dek_df['DEK_DATE'] = new_date_series
    dek_df.dropna(inplace=True)
    dek_df.drop(columns=['DEKAD', 'DATE', 'COVER'], inplace=True)
    lta_df = dek_df.groupby(['IDREGION', 'DEK_DATE']).mean().reset_index()
    lta_df['DEK_DATE'] = pd.to_datetime(lta_df['DEK_DATE'])
    lta_df.sort_values(by=['DEK_DATE'], inplace=True)
    print('LTA DF -> ')
    print(lta_df.head())
    lta_df.rename(columns={'DEK_DATE': 'DATE'}, inplace=True)
    lta_df.to_csv(temp_workspace_output_rum + os.sep + 'LTA_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv')

print('### Exporting charts for results')
### Export charts for results
colors = ['red', 'green', 'blue', 'orange', 'purple', 'brown', 'cyan']
if fl_charts == 1:
    for idreg in list(np.unique(rum_gdd_dfs[0]['IDREGION'].values)):
        nrows, ncols = 1, 3
        dx, dy = 3, 2.4
        figsize = plt.figaspect(float(dy * nrows) / float(dx * ncols))
        fig, axes = plt.subplots(nrows, ncols, figsize=figsize, layout='constrained')
        axes[0].set_box_aspect(1)
        axes[1].set_box_aspect(1)
        axes[2].set_box_aspect(1)

        if os.path.isfile(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv') and (fl_lta == 1 or fl_lta == 2):
            print('Charting LTA from file -> ' + str(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv'))

            lta_df = pd.read_csv(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD_' + str(sos_method) + '_' + str(crop_id) + '.csv')
            ax0 = lta_df.loc[lta_df['IDREGION'] == idreg].plot(x='BIN', y='RUM', kind='line', ax=axes[0],
                                                               color='black', xlabel='GDD', label='LTA',
                                                               ylabel='fAPAR', ylim=(0., 1.),
                                                               title='fAPAR per GDD at dekad ' + str(
                                                                   date2dekad(end_date, '%Y%m%d')[0]).zfill(
                                                                   2))
            rum_gdd_dfs[0][rum_gdd_dfs[0]['IDREGION'] == idreg].plot(x='BIN', y='RUM', kind='line', ax=ax0,
                                                                     color=colors[0],
                                                                     label=end_years[0])

            if px_perc_threshold > 0.:
                if len(rum_gdd_dfs[0][rum_gdd_dfs[0]['PX_PERC'] <= px_perc_threshold]['BIN']) > 0:
                    first_bin_below_threshold = rum_gdd_dfs[0][rum_gdd_dfs[0]['PX_PERC'] <= px_perc_threshold]['BIN'].iloc[0]
                    print('First bin below threshold: ' + str(first_bin_below_threshold))
                    if first_bin_below_threshold > 0:
                        ax0.axvline(x=first_bin_below_threshold, color='blue',
                                    linestyle='--')  # , label=f'PX_PERC <= {px_perc_threshold} at BIN {first_bin_below_threshold}')
                else:
                    print('Pixel Threshold is always above ' + str(px_perc_threshold*100) + '%')

            ax0.grid(True)

        else:

            ax0 = rum_gdd_dfs[0][rum_gdd_dfs[0]['IDREGION'] == idreg].plot(x='BIN', y='RUM', kind='line', ax=axes[0],
                                                                           color=colors[0], xlabel='GDD',
                                                                           label=end_years[0],
                                                                           ylabel='fAPAR', ylim=(0., 1.),
                                                                           title='fAPAR per GDD at dekad ' + str(
                                                                               date2dekad(end_date, '%Y%m%d')[0]).zfill(
                                                                               2))

        if len(rum_gdd_dfs) > 1:
            for i in range(1, len(rum_gdd_dfs)):
                print(str(i))
                rum_gdd_dfs[i][rum_gdd_dfs[i]['IDREGION'] == idreg].plot(x='BIN', y='RUM', kind='line', ax=ax0,
                                                                         color=colors[i],
                                                                         label=end_years[i])

        if os.path.isfile(temp_workspace_output_rum + os.sep + 'LTA_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv') and (fl_lta == 1 or fl_lta == 2):

            lta_df = pd.read_csv(temp_workspace_output_rum + os.sep + 'LTA_RUM_DEK_' + str(sos_method) + '_' + str(crop_id) + '.csv')

            ax1 = lta_df.loc[lta_df['IDREGION'] == idreg].plot(x='DATE', y='RUM', kind='line', ax=axes[1],
                                                               color='black', xlabel='Time', label='LTA',
                                                               ylabel='fAPAR', ylim=(0., 1.),
                                                               title='fAPAR per dekad')

            rum_dek_dfs[0][rum_dek_dfs[0]['IDREGION'] == idreg].plot(x='DATE', y='RUM', kind='line', ax=ax1,
                                                                     color=colors[0],
                                                                     label=end_years[0])
            ax1.grid(True)
        else:
            ax1 = rum_dek_dfs[0][rum_dek_dfs[0]['IDREGION'] == idreg].plot(x='DATE', y='RUM', kind='line', ax=axes[1],
                                                                           c=colors[0],
                                                                           label=end_years[0],
                                                                           xlabel='Time',
                                                                           ylabel='fAPAR', ylim=(0., 1.),
                                                                           title='fAPAR per dekad')

        if len(rum_dek_dfs) > 1:
            for i in range(1, len(rum_dek_dfs)):
                rum_dek_dfs[i][rum_dek_dfs[i]['IDREGION'] == idreg].plot(x='DATE', y='RUM', kind='line', ax=ax1,
                                                                         color=colors[i], label=end_years[i])

        ax2 = rum_gdd_dfs[0][rum_gdd_dfs[0]['IDREGION'] == idreg].plot(x='BIN', y='PX_COUNT', kind='area', ax=axes[2],
                                                                       color='red',
                                                                       ylabel='Pixels number',
                                                                       title='Image pixels # per BIN', xlim=(0, 5000),
                                                                       xticks=[0, 1000, 2000, 3000, 4000, 5000],
                                                                       alpha=1,
                                                                       label=end_years[0])
        if len(rum_gdd_dfs) > 1:
            for i in range(1, len(rum_gdd_dfs)):
                rum_gdd_dfs[i][rum_gdd_dfs[i]['IDREGION'] == idreg].plot(x='BIN', y='PX_COUNT', kind='area', ax=ax2,
                                                                         color=colors[i], alpha=1, label=end_years[i])

        # axes[2].set_xticklabels(labels)
        # axes[2].get_legend().remove()
        for label in axes[2].get_xticklabels(which='major'):
            label.set(rotation=0, horizontalalignment='center', fontsize=8)
        labels = [item.get_text()[5:] for item in ax1.get_xticklabels()]
        ax1.set_xticklabels(labels)
        for label in axes[1].get_xticklabels(which='major'):
            label.set(rotation=30, horizontalalignment='right', fontsize=8)

        if len(rum_gdd_dfs) > 1:
            plt.suptitle(
                'Analysis Period: from ' + start_day + '-' + start_month + ' to ' + end_day + '-' + end_month + ' -  NUTS code: ' + idreg + ' - based on ' + sos_method_label + ' - crop id: ' + str(crop_id))
        else:
            plt.suptitle('Analysis Period: from ' + start_day + '-' + start_month + '-' + str(sorted(start_years)[
                                                                                                  0]) + ' to ' + end_day + '-' + end_month + '-' + str(
                sorted(end_years)[0]) + ' /  NUTS code: ' + idreg + ' - based on ' + sos_method_label  + ' - crop id: ' + str(crop_id))
        plt.savefig(
            temp_workspace_output_charts + os.sep + str(sorted(start_years)[0]) +
            date2dekad((str(sorted(start_years)[0]) + start_month + start_day), '%Y%m%d')[0].zfill(
                2) + '_' + str(sorted(end_years)[-1]) + str(date2dekad(end_date, '%Y%m%d')[0]).zfill(
                2) + '_' + str(
                idreg) + '_RUM_' + str(sos_method) + '_' + str(crop_id) + '.png')
        plt.close()

for fn in os.listdir(temp_workspace_output_rum):
    if fn[-4:] == '.csv' and fn[:3] != 'LTA':
        sh.move(temp_workspace_output_rum + os.sep + fn,
                temp_workspace_output_rum + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7] + os.sep + fn)
    elif fn[:3] == 'LTA':
        sh.copy2(temp_workspace_output_rum + os.sep + fn,
                 temp_workspace_output_rum + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7] + os.sep + fn)

for fn in os.listdir(temp_workspace_output_charts):
    if fn[-4:] == '.png':
        sh.move(temp_workspace_output_charts + os.sep + fn,
                temp_workspace_output_charts + os.sep + 'NUTS' + str(sys.argv[8]) + os.sep + sys.argv[7] + os.sep + fn)

print(datetime.now())
print('### PROCESS ENDED WITH NO ERRORS ####')
