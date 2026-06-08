import logging
import os
import sys
import pandas as pd
import geopandas as gpd
from datetime import datetime
import math

##basic configurations

temp_workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
temp_workspace_meteo = temp_workspace + os.sep + 'meteo'
temp_workspace_rs = temp_workspace + os.sep + 'rs'
temp_workspace_input = temp_workspace + os.sep + 'input'
temp_workspace_output = temp_workspace + os.sep + 'output'

arable_rst = temp_workspace_input + os.sep + 'working/1003.tif'
arable_afi_rst = temp_workspace_input + os.sep + 'working/1003_AFI.tif'

admin_nuts2 = temp_workspace_input + os.sep + 'working/NUTS2.tif'
admin_nuts3 = temp_workspace_input + os.sep + 'working/NUTS3.tif'
admin_mapping_file_nuts2 = temp_workspace_input + os.sep + 'NUTS2_EUCORE.txt'
admin_mapping_file_nuts3 = temp_workspace_input + os.sep + 'NUTS3.txt'
admin_nuts2_shp = temp_workspace_input + os.sep + 'LEVEL_2_CLIP_2024.shp'
admin_nuts3_shp = temp_workspace_input + os.sep + 'LEVEL_3.shp'
grid_10km = temp_workspace_input + os.sep + 'EU_grid_10km_ext_clip.shp'

sos_eos_base_path = temp_workspace_output + os.sep + 'sos_eos'
arable_sos_eos_file = sos_eos_base_path + os.sep + 'arable' + os.sep + 'arable_sos_eos_all_nuts.csv'
cty_sos_eos_file = sos_eos_base_path + os.sep  + 'cty' + os.sep + 'crops_sos_eos_50.csv'
mce_sos_eos_path = sos_eos_base_path + os.sep  + 'mce'
sos_doy_by_method = sos_eos_base_path + os.sep + 'input_csv' + os.sep + 'sos_mean_by_method.csv'

#crop types codes
crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'grain_maize' : 1130, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}



country_codes_list = [
    'AT', 'BE', 'BG', 'CY', 'CZ', 'DE', 'DK', 'EE', 'ES', 'FI',
    'FR', 'EL', 'HR', 'HU', 'IE', 'IT', 'LT', 'LU', 'LV', 'MT',
    'NL', 'PL', 'PT', 'RO', 'SE', 'SI', 'SK', 'UK', 'UA', 'UKR', 'TR'
]
def season_doy2date(seasdoy, year):

    if seasdoy > 365:
        doy = seasdoy - 365
    else:
        doy = seasdoy
    date = datetime.strptime(f"{year}-{doy}", "%Y-%j")

    return date.date()

def doy2date(doy, year):

    date = datetime.strptime(f"{year}-{doy}", "%Y-%j")
    return date.date()

def date2dekad(specific_date, frmt):

    date_p = datetime.strptime(specific_date, frmt)
    mnt = date_p.month
    day_of_the_month = date_p.day

    dekad_month = (mnt - 1) * 3
    if day_of_the_month % 10 > 0:
        dekad_day = int(day_of_the_month / 10) + 1
    else:
        dekad_day = int(day_of_the_month / 10)

    return dekad_month + dekad_day

def dekad2date(dekad, year, frmt):

    print(dekad)
    dekad = int(dekad)
    month = str((math.ceil((dekad / 3)))).zfill(2)
    day = str([1,11,21][(dekad % 3) - 1]).zfill(2)
    date = datetime.strptime(f"{day}-{month}-{year}", frmt)
    return date.date()


def get_sos_by_idregion_crop_method(idregion, crop, method):
    previous_year = False
    df_sos = pd.read_csv(sos_doy_by_method)
    mask = ((df_sos["NUTS_CODE"] == idregion)
            & (df_sos["METHOD"] == int(method))
            & (df_sos["CROP"] == int(crop)))
    if len(df_sos.loc[mask, "SOS"]) == 0:
        return -1, -1
    else:
        sos_doy = df_sos.loc[mask, "SOS"].iat[0]

    # sos_doy = df_sos["SOS"][df_sos["NUTS_CODE"] == idregion][df_sos["METHOD"] == method][df_sos["CROP"] == crop].values[0]
    print('Sos DOY found: ' + str(sos_doy))
    if sos_doy < 365:
        previous_year = True
        sos_date = season_doy2date(sos_doy, year_of_interest - 1) #doy relate to the previous year
    else:
        sos_date = season_doy2date(sos_doy, year_of_interest)
    print("Sos date -> " + str(sos_date))
    #retrievie the correct starting date for the dekad (days 1,11,21)
    sos_dekad = date2dekad(datetime.strftime(sos_date, "%Y-%m-%d"), "%Y-%m-%d")
    sos_date = dekad2date(sos_dekad, sos_date.year, "%d-%m-%Y")

    eos_date = dekad2date(eos_dekad, year_of_interest, "%d-%m-%Y")
    return sos_date, eos_date

def get_sos_eos_by_idregion(idregion, year):

    #get sos by idregion on arable land
    df_sos_eos = pd.read_csv(arable_sos_eos_file)
    sos_1_dek = df_sos_eos["SOS_DEKAD"][df_sos_eos["NUTS_CODE"] == idregion].values
    eos_1_dek = df_sos_eos["EOS_DEKAD"][df_sos_eos["NUTS_CODE"] == idregion].values
    sos_2_dek = df_sos_eos["SOS_2_DEKAD"][df_sos_eos["NUTS_CODE"] == idregion].values
    eos_2_dek = df_sos_eos["SOS_2_DEKAD"][df_sos_eos["NUTS_CODE"] == idregion].values

    #if 2 different season are present choose the main one.
    season1_duration = 0
    season2_duration = 0

    starting_date = datetime.strptime('01-01-' + str(year), "%d-%m-%Y")
    ending_date = datetime.strptime('31-10-' + str(year), "%d-%m-%Y")

    if eos_1_dek > sos_1_dek:
        season1_duration = eos_1_dek - sos_1_dek
    else:
        season1_duration = eos_1_dek + (36 - sos_1_dek)

    print(sos_2_dek, eos_2_dek)
    if pd.notna(sos_2_dek) and pd.notna(eos_2_dek):
        print("processing sos2----")

        if eos_2_dek > sos_2_dek:
            season2_duration = eos_2_dek - sos_2_dek
        else:
            season2_duration = eos_2_dek + (36 - sos_2_dek)

    print('Season duration 1: ' + str(season1_duration))

    if season1_duration >= season2_duration:

        if sos_1_dek > eos_1_dek:
            #Season starting the year before
            starting_date = dekad2date(sos_1_dek, year - 1, "%d-%m-%Y")
            ending_date = dekad2date(eos_1_dek, year, "%d-%m-%Y")

        elif sos_1_dek < eos_1_dek:
            #season within the same year
            starting_date = dekad2date(sos_1_dek, year, "%d-%m-%Y")
            ending_date = dekad2date(eos_1_dek, year, "%d-%m-%Y")

    else:

        if sos_2_dek > eos_2_dek:
            # Season starting the year before
            starting_date = dekad2date(sos_2_dek, year - 1, "%d-%m-%Y")
            ending_date = dekad2date(eos_2_dek, year, "%d-%m-%Y")

        elif sos_2_dek < eos_2_dek:
            # season within the same year
            starting_date = dekad2date(sos_2_dek, year, "%d-%m-%Y")
            ending_date = dekad2date(eos_2_dek, year, "%d-%m-%Y")

    return starting_date, ending_date

if sys.argv[1] != '#':
    year_of_interest = int(sys.argv[1])
else:
    year_of_interest = datetime.now().year

if sys.argv[2] != '#':
    sos_type = int(sys.argv[2]) # what kind of SOS to take ARABLE -> 0; CTY -> 1; EMERGENCE -> 2
else:
    sos_type = 0

if sys.argv[3] != '#':
    idregion = str(sys.argv[3])
else:
    idregion = []

if sys.argv[4] != '#':
    idcrop = sys.argv[4]
else:
    idcrop = 1003

if sys.argv[5] != '#':
    chart_type = sys.argv[5] # what to represent on the chart: 0 -> MTA, PREV YEAR, CuRRENT YEAR ; 1 -> MTA, CURRENT YEAR; 2 -> CUURRENT YEAR ONLY
else:
    chart_type = 1

if sys.argv[6] != '#':
    if int(sys.argv[6]) == 99:

        eos_dekad = date2dekad(datetime.strftime(datetime.now(), "%Y-%m-%d"), "%Y-%m-%d") - 1 # -1 solo questa volta

        print('Using current dekad: ' + str(eos_dekad))
    else:
        eos_dekad = sys.argv[6] # fixed EOS dekad 30 (31 Ottobre)
else:
    eos_dekad = 30

if sos_type == 0:
    print('Overriding cropid to 1003 for sos type = arable')
    idcrop = 1003


start_date, end_date = get_sos_by_idregion_crop_method(idregion, idcrop, sos_type)
if start_date == -1:
    exit -1

fixed_eos_date = dekad2date(30, year_of_interest, "%d-%m-%Y")

print(start_date, end_date)
# Parameters
# what kind of SOS to take ARABLE -> 0; CTY -> 1; EMERGENCE -> 2
cross_year_season = 0
if start_date.year < end_date.year:
    cross_year_season = 1
    print('Calculating a cross-year period...')
else:
    print('Calculating single-year period...')

if chart_type == '0':
    print('Charting MTA + previous year + YOI')
    os.system('C:/Apps/Python39/python.exe ./thermal_sum_series_sos_eos.py ' + "ALL" + ' ' +
              "ALL" + ' ' + '1' + ' ' + '1' + ' ' + '1' + ' ' + '0' + ' ' + idregion + ' ' + '2' + ' ' + str(
        start_date.day) + ' ' + str(start_date.month) + ' ' + str(fixed_eos_date.day) + ' ' + str(
        fixed_eos_date.month) + ' ' + '0.8' + ' ' +  str(sos_type) + ' ' + str(idcrop) + ' ' + str(cross_year_season))
    os.system(
        'C:/Apps/Python39/python.exe ./thermal_sum_series_sos_eos.py ' + "['" + str(year_of_interest - 1) + "','" + str(year_of_interest) + "']" + ' ' +
        "['" + str(year_of_interest - 1) + "','" + str(year_of_interest ) + "']" + ' ' + '1' + ' ' + '1' + ' ' + '2' + ' ' + '1' + ' ' + idregion + ' ' + '2' + ' ' + str(
            start_date.day) + ' ' + str(start_date.month) + ' ' + str(end_date.day) + ' ' + str(
            end_date.month) + ' ' + '0.8' + ' ' +  str(sos_type) + ' ' + str(idcrop) + ' ' + str(cross_year_season))

elif chart_type == '1':
    print('Charting MTA + YOI')
    print('#########################  performing MTA calculations #################################')
    os.system('C:/Apps/Python39/python.exe ./thermal_sum_series_sos_eos.py ' + "ALL" + ' ' +
              "ALL" + ' ' + '1' + ' ' + '1' + ' ' + '1' + ' ' + '0' + ' ' + idregion + ' ' + '2' + ' ' + str(
        start_date.day) + ' ' + str(start_date.month) + ' ' + str(fixed_eos_date.day) + ' ' + str(
        fixed_eos_date.month) + ' ' + '0.8' + ' ' +  str(sos_type) + ' ' + str(idcrop) + ' ' + str(cross_year_season))
    print('########################  performing year of interest calculation ############################')
    os.system(
        'C:/Apps/Python39/python.exe ./thermal_sum_series_sos_eos.py ' + "['" + str(year_of_interest) + "']" + ' ' +
        "['" + str(year_of_interest) + "']" + ' ' + '1' + ' ' + '1' + ' ' + '2' + ' ' + '1' + ' ' + idregion + ' ' + '2' + ' ' + str(
            start_date.day) + ' ' + str(start_date.month) + ' ' + str(end_date.day) + ' ' + str(
            end_date.month) + ' ' + '0.8' + ' ' + str(sos_type) + ' ' + str(idcrop) + ' ' + str(cross_year_season))

elif chart_type == '2':
    print('Charting only YOI')
    os.system(
        'C:/Apps/Python39/python.exe ./thermal_sum_series_sos_eos.py ' + "['" + str(year_of_interest) + "']" + ' ' +
        "['" + str(year_of_interest) + "']" + ' ' + '1' + ' ' + '1' + ' ' + '0' + ' ' + '1' + ' ' + idregion + ' ' + '2' + ' ' + str(
            start_date.day) + ' ' + str(start_date.month) + ' ' + str(end_date.day) + ' ' + str(
            end_date.month) + ' ' + '0.8' + ' ' +  str(sos_type) + ' ' + str(idcrop) + ' ' + str(cross_year_season))

