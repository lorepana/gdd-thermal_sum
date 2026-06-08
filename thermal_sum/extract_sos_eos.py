import os
import sys
import timeit
import shutil as sh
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
import glob

gd = Geodesy()
years = [yr for yr in range(2017, 2024)]
# years = [2023]
months = [mn for mn in range(1,13)]
dek_days = [1,11,21]
dek_dates = []
for mn in months:
    for dy in dek_days:
        date = datetime.strptime('2000' + '-' + str(mn).zfill(2) + '-' + str(dy).zfill(2), '%Y-%m-%d')
        dek_dates.append(date)

d = pd.to_datetime(dek_dates, format='%Y-%m-%d')
# Create variable used for time axis
time_var = xr.Variable('time', d)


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
    dst_out = driver.Create(outraster, out_raster_matrix.shape[1], out_raster_matrix.shape[0], 1, data_type, options=['COMPRESS=LZW','TILED=YES','BIGTIFF=IF_SAFER'])
    dst_out.SetGeoTransform([bounds[0], pixel_size, 0, bounds[3], 0, -pixel_size])
    dst_out.SetProjection(ds_rst_in.GetProjection())
    band = dst_out.GetRasterBand(1)
    band.WriteArray(out_raster_matrix)

#input files and paths configuration
workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
workspace_input = workspace + os.sep + 'input'
workspace_output = workspace + os.sep + 'output'

arable_afi_rst = workspace_input + os.sep + '1003_AFI.tif'
admin_nuts2 = workspace_input + os.sep + 'NUTS2.tif'
admin_nuts3 = workspace_input + os.sep + 'NUTS3.tif'
admin_mapping_file_nuts2 = workspace_input + os.sep + 'NUTS2.txt'
admin_mapping_file_nuts3 = workspace_input + os.sep + 'NUTS3.txt'
admin_nuts2_shp = workspace_input + os.sep + 'LEVEL_2_CLIP_2024.shp'
admin_nuts3_shp = workspace_input + os.sep + 'LEVEL_3.shp'

workspace_input_ct = workspace_input + os.sep + 'copernicus_cty'
workspace_output_ct_resampled = workspace_input_ct + os.sep + 'copernicus_cty_resampled'

# workspace_output_ct_afi = workspace_input_ct + os.sep + 'LC_2023/AFI'

workspace_input_pheno = workspace_input + os.sep + 'pheno_active'
workspace_input_pheno_eur = workspace_input_pheno + os.sep + 'eur_crop'
workspace_output_pheno = workspace_output + os.sep + 'sos_eos'


#crop types codes
crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'grain_maize' : 1130, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}
# crop_type_codes = {'barley': 1120}
# crop_type_codes = {'grain_maize' : 1130}
# crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}
country_codes_list = [
    'AT', 'BE', 'BG', 'CY', 'CZ', 'DE', 'DK', 'EE', 'ES', 'FI',
    'FR', 'EL', 'HR', 'HU', 'IE', 'IT', 'LT', 'LU', 'LV', 'MT',
    'NL', 'PL', 'PT', 'RO', 'SE', 'SI', 'SK', 'UK', 'UA', 'UKR', 'TR'
]

#retrieve a list of global geotiff images:
global_geotiff_list = [str(workspace_input_pheno + os.sep + img) for img in
                sorted(os.listdir(workspace_input_pheno))]

afi_threshold = 50

#crop on EUR WGS extent and then reproject to LAEA
wnd_name_geo = 'EUR_RS_WGS'
wnd_name_prj = 'EUR_RS_PRJ'
bounds_geo = gd.get_rs_wdw_bounds(wnd_name_geo)
bounds_prj = gd.get_rs_wdw_bounds(wnd_name_prj)

# for img in global_geotiff_list:
#     ro = RumObject(img_template=img, glo_wnd='GLO1')
#     clip_by_bounds(inraster=img,
#                              outraster=workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '_wgs.tif',
#                              bounds=bounds_geo)
#     gd.project_raster(in_raster=workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '_wgs.tif',
#                       out_raster=workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '_LAEA.tif',
#                       srs_out_wkt=gd.get_rs_srs_as_wkt('EUR_RS_PRJ'), out_cell_size=500)
#     clip_by_bounds(inraster=workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '_LAEA.tif',
#                              outraster=workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '.tif',
#                              bounds=bounds_prj)
#
#     os.unlink(workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '_wgs.tif')
#     os.unlink(workspace_input_pheno_eur + os.sep + os.path.basename(img)[:-4] + '_LAEA.tif')


# Function to extract SOS/EOS for a given NUTS level (multi-season support)
def extract_sos_eos_for_nuts(ds, nuts_mask_name, mapping_file, nuts_level_name, crop_type_id, ref_year, afi_threshold):
    """
    Extract Start of Season (SOS) and End of Season (EOS) for each NUTS region.
    Supports detection of 1 or 2 phenological seasons per region.

    Only considers pixels with arable land (arable_afi_mask > 0) for percentage calculations.
    - SOS: first dekad with >= 25% active pixels (within arable land)
    - EOS: first dekad after SOS with < 25% active pixels (within arable land)

    Algorithm scans all 36 dekads and identifies all SOS/EOS transitions to determine:
    - Single season: SOS, EOS
    - Double season: SOS, EOS, SOS_2, EOS_2

    Parameters:
    - ds: xarray Dataset with 'activation' variable, nuts mask, and arable_afi_mask
    - nuts_mask_name: name of the nuts mask coordinate (e.g., 'nuts2_mask')
    - mapping_file: path to the NUTS lookup file
    - nuts_level_name: string identifier for output (e.g., 'NUTS2')

    Returns:
    - DataFrame with columns: NUTS_CODE, SOS_DEKAD, EOS_DEKAD, SOS_2_DEKAD, EOS_2_DEKAD, NUTS_LEVEL
    """
    ds_ram = ds.copy().compute().persist()
    print(f"\n{'='*60}")
    print(f"Processing {nuts_level_name}...")
    print(f"{'='*60}\n")
    print("Note: Only pixels with arable land (AFI > 0) are considered")
    print("Algorithm: Multi-season detection (1 or 2 seasons)\n")

    # Load NUTS lookup table
    df_nuts_map = pd.read_csv(mapping_file, sep=';')
    print(f"Loaded {len(df_nuts_map)} {nuts_level_name} regions from lookup file")

    # Get arable AFI mask for filtering
    afi_mask = ds_ram.coords['arable_mask']
    # get crop mask by year
    crop_mask = ds_ram.coords['cty_' + str(ref_year)]
    # get crops AFIs
    crop_afi = ds_ram.coords['afi_' + str(crop_type_id)]
    print('########### CROP AFI COORD ######################')
    print(crop_afi)
    # Get unique NUTS IDs from the raster (excluding 0 = NoData)
    nuts_mask = ds_ram.coords[nuts_mask_name].where(crop_afi >= afi_threshold)
    unique_nuts_ids = np.unique(nuts_mask.values)
    unique_nuts_ids = unique_nuts_ids[unique_nuts_ids > 0]  # Remove 0 (NoData)

    print(f"Found {len(unique_nuts_ids)} unique {nuts_level_name} IDs in raster")

    results = []
    # Process each NUTS region
    for i, nuts_id in enumerate(unique_nuts_ids, 1):
        # Get NUTS code from lookup table
        nuts_row = df_nuts_map[df_nuts_map['LUT_ID'] == nuts_id]

        if nuts_row.empty:
            print(f"Warning: NUTS ID {nuts_id} not found in lookup table, skipping...")
            continue

        nuts_code = nuts_row.iloc[0]['IDREGION']

        print(f"[{i}/{len(unique_nuts_ids)}] Processing {nuts_code} (ID: {nuts_id})...", end=" ")


        if (nuts_code[:2] or str.split(nuts_code,'_')[0]) in country_codes_list:
            # Calculate percentage of active pixels for each dekad
            percentages = []
            area_percentages = []
            # Sum AFI values, as they are fraction of a 500x500m pixel they represent an area. (1% of 500x500 pixel = 25m2)
            total_region_pixels_value = crop_afi.where(nuts_mask == nuts_id).sum(skipna=True).values
            # Sum in hectares
            total_actual_area = ((total_region_pixels_value / 100) * 250000) * 0.0001

            for dekad in range(1, 37):  # Dekads 1-36
                # Get activation data for this dekad (assuming time dimension has one element)
                activation_dekad = ds_ram['activation'].sel(dekads=dekad).isel(time=0)
                # print('####### DS activation_dekad ###########')
                # print(activation_dekad)
                # Apply NUTS mask AND arable land mask (AFI > 0) to get only arable pixels in this region
                # region_pixels = activation_dekad.where((nuts_mask == nuts_id) & (afi_mask > 0))
                region_pixels = activation_dekad.where((nuts_mask == nuts_id) & (crop_afi >= afi_threshold))
                # Count total valid arable pixels (not NaN) in this region
                total_pixels = np.count_nonzero(~np.isnan(region_pixels.values))


                # print('total pixels = ' + str(total_pixels))
                # print('total pixel area = ' + str(total_region_pixels_value))

                if total_pixels == 0:
                    percentages.append(0.0)
                    area_percentages.append((0.0))
                    continue

                # Count active pixels (value == 1) within arable land
                active_pixels = np.count_nonzero(region_pixels.values == 1)
                active_area = crop_afi.where(region_pixels.values == 1).sum(skipna=True).values
                active_actual_area = ((active_area / 100) * 250000) * 0.0001

                # print('active pixels = ' + str(active_pixels))
                # print('active area = ' + str(active_area))
                # Calculate percentages
                percentage = (active_pixels / total_pixels) * 100
                area_percentage = (active_area / total_region_pixels_value) * 100
                actual_area_percentage = (active_actual_area / total_actual_area) * 100
                # print('percentage = ' + str(percentage))
                # print('area_percentage = ' + str(area_percentage))

                percentages.append(percentage)
                area_percentages.append(actual_area_percentage)
                activation_dekad.close()

            # Find all SOS and EOS transitions across all 36 dekads
            sos_transitions = []  # List of dekads where SOS occurs (transition from <25% to >=25%)
            eos_transitions = []  # List of dekads where EOS occurs (transition from >=25% to <25%)

            for dekad_idx in range(1, 37):
                pct_current = area_percentages[dekad_idx - 1]
                pct_previous = area_percentages[dekad_idx - 2] if dekad_idx > 1 else 0.0

                # SOS: transition from <25% to >=25%
                if pct_previous < 15.0 and pct_current >= 15.0:
                    sos_transitions.append(dekad_idx)

                # EOS: transition from >=25% to <25%
                if pct_previous >= 15.0 and pct_current < 15.0:
                    eos_transitions.append(dekad_idx)

            # Apply logic to determine final SOS/EOS values
            sos_dekad = None
            eos_dekad = None
            sos_2_dekad = None
            eos_2_dekad = None

            num_sos = len(sos_transitions)
            num_eos = len(eos_transitions)

            if num_sos == 0:
                # No season detected
                pass
            elif num_sos == 1 and num_eos == 0:
                # Only SOS, no EOS (season starts but never ends)
                sos_dekad = sos_transitions[0]
            elif num_sos == 1 and num_eos == 1:
                # Simple case: 1 season
                sos_dekad = sos_transitions[0]
                eos_dekad = eos_transitions[0]
            elif num_sos == 2 and num_eos == 1:
                # SOS, EOS, SOS_#2 but no EOS_#2
                # Rule 2.2.1.1: SOS_#2 is the real SOS, keep original EOS
                sos_dekad = sos_transitions[1]  # SOS_#2 becomes SOS
                eos_dekad = eos_transitions[0]
            elif num_sos == 2 and num_eos == 2:
                # SOS, EOS, SOS_#2, EOS_#2
                # Rule 2.2.1.2: Two seasons detected
                sos_dekad = sos_transitions[0]
                eos_dekad = eos_transitions[0]
                sos_2_dekad = sos_transitions[1]
                eos_2_dekad = eos_transitions[1]
            elif num_sos >= 3 and num_eos >= 2:
                # SOS, EOS, SOS_#2, EOS_#2, SOS_#3
                # Rule 2.2.1.2.1: SOS_#3 becomes the real first SOS
                if num_sos >= 3:
                    sos_dekad = sos_transitions[2]  # SOS_#3 becomes SOS
                    eos_dekad = eos_transitions[0]
                    if num_eos >= 2:
                        sos_2_dekad = sos_transitions[1]  # or could be sos_transitions[0]?
                        eos_2_dekad = eos_transitions[1]
            else:
                # Other complex cases: use first SOS and first EOS
                sos_dekad = sos_transitions[0] if num_sos > 0 else None
                eos_dekad = eos_transitions[0] if num_eos > 0 else None
                if num_sos > 1:
                    sos_2_dekad = sos_transitions[1]
                if num_eos > 1:
                    eos_2_dekad = eos_transitions[1]

            print(f"SOS: {sos_dekad if sos_dekad else 'N/A'}, EOS: {eos_dekad if eos_dekad else 'N/A'}, "
                  f"SOS_2: {sos_2_dekad if sos_2_dekad else 'N/A'}, EOS_2: {eos_2_dekad if eos_2_dekad else 'N/A'}")

            results.append({
                'NUTS_CODE': nuts_code,
                'SOS_DEKAD': sos_dekad if sos_dekad else np.nan,
                'EOS_DEKAD': eos_dekad if eos_dekad else np.nan,
                'SOS_2_DEKAD': sos_2_dekad if sos_2_dekad else np.nan,
                'EOS_2_DEKAD': eos_2_dekad if eos_2_dekad else np.nan,
                'TOTAL_AREA_HA': total_actual_area,
                'NUTS_LEVEL': nuts_level_name,
                'YEAR': yr,
                'CROP': crop_id,
                'THRESHOLD': afi_threshold
            })
    ds_ram.close()
    return pd.DataFrame(results)

# create a datarray from thr cropped geotiffs
# Adding dekads as dim to be compliant with tts dataset
dekaks_var = xr.Variable('dekads', [dk for dk in range(1,37)])
eur_geotiff_list = [workspace_input_pheno_eur + os.sep + img for img in os.listdir(workspace_input_pheno_eur)]
crop_type_geotiff_list = [str(workspace_output_ct_resampled + os.sep + img) for img in
                sorted(os.listdir(workspace_output_ct_resampled))]

###### Main #######
for yr in years:

    da_activation_rasters = xr.concat([rioxarray.open_rasterio(i) for i in eur_geotiff_list],
                                      dim=dekaks_var)
    da_activation_rasters = da_activation_rasters.expand_dims(time=time_var)
    print(da_activation_rasters)

    ds_activation_rasters = da_activation_rasters.to_dataset("band")
    ds_activation_rasters = ds_activation_rasters.rename({1: 'activation'})
    print(ds_activation_rasters)

    # aggiungo le maschere delle regioni NUTS2, NUTS3 e quella di arable land
    da_arable = rioxarray.open_rasterio(arable_afi_rst)
    da_admin_nuts2 = rioxarray.open_rasterio(admin_nuts2)
    da_admin_nuts3 = rioxarray.open_rasterio(admin_nuts3)

    ds_activation_rasters.coords['arable_mask'] = (('y', 'x'), da_arable.sel(band=1).data)
    ds_activation_rasters.coords['nuts2_mask'] = (('y', 'x'), da_admin_nuts2.sel(band=1).data)
    ds_activation_rasters.coords['nuts3_mask'] = (('y', 'x'), da_admin_nuts3.sel(band=1).data)

    # add crop type masks for every year
    for img in crop_type_geotiff_list:
        ref_year = os.path.basename(img)[(len(os.path.basename(img)) - 11):-7]
        if str(ref_year) == str(yr):
            print('Reference crop type mask added for: ' + str(ref_year))
            da_cty = rioxarray.open_rasterio(img)
            ds_activation_rasters.coords['cty_' + str(ref_year)] = (('y', 'x'), da_cty.sel(band=1).data)



    crop_afi_geotiff_list = [str(workspace_input_ct + os.sep + 'LC_' + str(yr) + os.sep + 'AFI' + os.sep + img) for
                             img in
                             sorted(os.listdir(workspace_input_ct + os.sep + 'LC_' + str(yr) + os.sep + 'AFI'))]

    for img in crop_afi_geotiff_list:
        crop_id = os.path.basename(img)[(len(os.path.basename(img)) - 8):-4]
        print('Reference crop type AFI added for: ' + str(crop_id))
        da_afi = rioxarray.open_rasterio(img)
        ds_activation_rasters.coords['afi_' + str(crop_id)] = (('y', 'x'), da_afi.sel(band=1).data)
    # print(ds_activation_rasters)
    # # ds_activation_rasters.nuts2_mask.plot()
    # # plt.show()

    for key, value in crop_type_codes.items():

        # Extract SOS/EOS for NUTS2
        print("\n" + "=" * 80)
        print("EXTRACTING SOS/EOS FOR ALL NUTS REGIONS (MULTI-SEASON) FOR CROP: " + key)
        print("=" * 80)
        df_sos_eos_nuts2 = extract_sos_eos_for_nuts(
            ds=ds_activation_rasters,
            nuts_mask_name='nuts2_mask',
            mapping_file=admin_mapping_file_nuts2,
            nuts_level_name='NUTS2',
            crop_type_id=value,
            ref_year=yr,
            afi_threshold=afi_threshold
        )

        # # Extract SOS/EOS for NUTS3
        # df_sos_eos_nuts3 = extract_sos_eos_for_nuts(
        #     ds=ds_activation_rasters,
        #     nuts_mask_name='nuts3_mask',
        #     mapping_file=admin_mapping_file_nuts3,
        #     nuts_level_name='NUTS3',
        #     crop_type_id=value,
        #     ref_year=2023
        # )

        # Combine both results
        # df_sos_eos_combined = pd.concat([df_sos_eos_nuts2, df_sos_eos_nuts3], ignore_index=True)
        df_sos_eos_combined = pd.concat([df_sos_eos_nuts2,], ignore_index=True)
        # Display summary statistics
        print("\n" + "="*80)
        print("SUMMARY STATISTICS")
        print("="*80)
        # print(f"\nTotal regions processed: {len(df_sos_eos_combined)}")
        print(f"  - NUTS2: {len(df_sos_eos_nuts2)}")
        # print(f"  - NUTS3: {len(df_sos_eos_nuts3)}")
        # print(f"\nRegions with valid SOS: {df_sos_eos_combined['SOS_DEKAD'].notna().sum()}")
        # print(f"Regions with valid EOS: {df_sos_eos_combined['EOS_DEKAD'].notna().sum()}")
        print(f"Regions with 2nd season (SOS_2): {df_sos_eos_combined['SOS_2_DEKAD'].notna().sum()}")
        print(f"Regions with 2nd season (EOS_2): {df_sos_eos_combined['EOS_2_DEKAD'].notna().sum()}")

        print("\nFirst 10 rows of results:")
        print(df_sos_eos_combined.head(10))

        # Export to CSV files
        os.makedirs(workspace_output_pheno, exist_ok=True)

        # output_file_combined = workspace_output_pheno + os.sep + key + '_' + str(afi_threshold) + '_sos_eos_all_nuts.csv'
        output_file_nuts2 = workspace_output_pheno + os.sep + str(yr) + os.sep + key + '_' + str(afi_threshold) + '_sos_eos_nuts2.csv'
        # output_file_nuts3 = workspace_output_pheno + os.sep + key + '_' + str(afi_threshold) + '_sos_eos_nuts3.csv'

        # df_sos_eos_combined.to_csv(output_file_combined, index=False)
        df_sos_eos_nuts2.to_csv(output_file_nuts2, index=False)
        # df_sos_eos_nuts3.to_csv(output_file_nuts3, index=False)

        print("\n" + "="*80)
        print("EXPORT COMPLETED")
        print("="*80)
        print(f"\nFiles saved:")
        # print(f"  - Combined: {output_file_combined}")
        print(f"  - NUTS2 only: {output_file_nuts2}")
        # print(f"  - NUTS3 only: {output_file_nuts3}")

    da_activation_rasters.close()
    ds_activation_rasters.close()

print("\nProcessing complete!")