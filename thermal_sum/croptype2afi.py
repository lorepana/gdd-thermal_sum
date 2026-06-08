
import datetime
import os
from osgeo import gdal
import numpy as np
import xarray as xr
import rioxarray
import dask.array as da
from dask import delayed
import dask

input_path = 'X:/dev/thermal_time_series/thermal_sum/data/input/copernicus_cty'
input_file = input_path + os.sep + 'HRLVLCC_CTY_v01_year_S2022-HR.tif'
output_path = input_path + os.sep + 'LC_2022'
afi_output_path = output_path + os.sep + 'AFI'

#input files and paths configuration
workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
workspace_input = workspace + os.sep + 'input'
workspace_output = workspace + os.sep + 'output'

arable_afi_rst = workspace_input + os.sep + '1003_AFI.tif'
admin_nuts2 = workspace_input + os.sep + 'NUTS2.tif'
admin_nuts3 = workspace_input + os.sep + 'NUTS3.tif'
admin_mapping_file_nuts2 = workspace_input + os.sep + 'NUTS2.txt'
admin_mapping_file_nuts3 = workspace_input + os.sep + 'NUTS3.txt'
admin_nuts2_shp = workspace_input + os.sep + 'LEVEL_2.shp'
admin_nuts3_shp = workspace_input + os.sep + 'LEVEL_3.shp'

workspace_input_ct = workspace_input + os.sep + 'copernicus_cty'
workspace_output_ct_resampled = workspace_input_ct + os.sep + 'copernicus_cty_resampled'

workspace_input_pheno = workspace_input + os.sep + 'pheno_active'
workspace_input_pheno_eur = workspace_input_pheno + os.sep + 'eur_crop'
workspace_output_pheno = workspace_output + os.sep + 'sos_eos'

#crop types codes
crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'grain_maize' : 1130, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}

def riclassifica_crop_mask_xarray(input_file, output_file, crop_id):
    """
    Riclassifica un crop mask usando xarray e la ram
    """
    da_rst = rioxarray.open_rasterio(input_file)
    print(da_rst)
    da_recl = da_rst.where(da_rst['band'] == crop_id, 1, 0)
    print(da_recl)

def processa_tile_10m(args):
    """
    Processa un singolo tile del raster 10m
    Ritorna: tuple (y_indices, x_indices, count_1_values, total_values) - solo i dati necessari
    """
    raster_10m_path, raster_500m_path, y_start, y_end, x_start, x_end = args

    ds_10m = gdal.Open(raster_10m_path, gdal.GA_ReadOnly)
    band_10m = ds_10m.GetRasterBand(1)
    gt_10m = ds_10m.GetGeoTransform()
    xsize_10m = ds_10m.RasterXSize
    ysize_10m = ds_10m.RasterYSize

    ds_500m = gdal.Open(raster_500m_path, gdal.GA_ReadOnly)
    gt_500m = ds_500m.GetGeoTransform()
    xsize_500m = ds_500m.RasterXSize
    ysize_500m = ds_500m.RasterYSize
    ds_500m = None

    # Parametri geotrasformazione
    x_min_500m, px_500m, _, y_max_500m, _, py_500m = gt_500m
    x_min_10m, px_10m, _, y_max_10m, _, py_10m = gt_10m

    # Leggi il tile
    h = min(y_end - y_start, ysize_10m - y_start)
    w = min(x_end - x_start, xsize_10m - x_start)

    if h <= 0 or w <= 0:
        ds_10m = None
        return np.array([]), np.array([]), np.array([]), np.array([])

    data_10m = band_10m.ReadAsArray(x_start, y_start, w, h)

    # Crea mesh di coordinate
    x_indices = np.arange(x_start, x_start + w)
    y_indices = np.arange(y_start, y_start + h)
    x_mesh, y_mesh = np.meshgrid(x_indices, y_indices)

    # Converti a coordinate geografiche
    x_geo = x_min_10m + (x_mesh + 0.5) * px_10m
    y_geo = y_max_10m + (y_mesh + 0.5) * py_10m

    # Converti a indici 500m
    x_500_idx = np.floor((x_geo - x_min_500m) / px_500m).astype(int)
    y_500_idx = np.floor((y_geo - y_max_500m) / py_500m).astype(int)

    # Maschera di validità
    valid_mask = (x_500_idx >= 0) & (x_500_idx < xsize_500m) & \
                 (y_500_idx >= 0) & (y_500_idx < ysize_500m)

    x_valid = x_500_idx[valid_mask]
    y_valid = y_500_idx[valid_mask]
    data_valid = data_10m[valid_mask]

    ds_10m = None

    # Ritorna solo gli indici e i valori, non matrici complete
    # Questo risparmia MOLTA memoria
    count_1_values = (data_valid == 1).astype(np.uint32)

    return y_valid, x_valid, count_1_values, np.ones_like(count_1_values, dtype=np.uint32)

def calcola_percentuale_dask(raster_10m, raster_500m_template, output_500m, chunks=2000):
    """
    Versione con Dask per distribuire il processing
    Installa con: pip install dask[array]
    """

    ds_10m = gdal.Open(raster_10m, gdal.GA_ReadOnly)
    band_10m = ds_10m.GetRasterBand(1)
    gt_10m = ds_10m.GetGeoTransform()
    xsize_10m = ds_10m.RasterXSize
    ysize_10m = ds_10m.RasterYSize
    ds_10m = None

    ds_500m = gdal.Open(raster_500m_template, gdal.GA_ReadOnly)
    gt_500m = ds_500m.GetGeoTransform()
    proj_500m = ds_500m.GetProjection()
    xsize_500m = ds_500m.RasterXSize
    ysize_500m = ds_500m.RasterYSize
    ds_500m = None

    # Parametri
    x_min_500m, px_500m, _, y_max_500m, _, py_500m = gt_500m
    x_min_10m, px_10m, _, y_max_10m, _, py_10m = gt_10m

    @delayed
    def processa_chunk(y_start, y_end, x_start, x_end):
        """Processa un chunk ritardato"""
        return processa_tile_10m((raster_10m, raster_500m_template,
                                  y_start, y_end, x_start, x_end))

    # Crea task graph
    tasks = []
    for y_start in range(0, ysize_10m, chunks):
        y_end = min(y_start + chunks, ysize_10m)
        for x_start in range(0, xsize_10m, chunks):
            x_end = min(x_start + chunks, xsize_10m)
            tasks.append(processa_chunk(y_start, y_end, x_start, x_end))

    # Computa in parallelo
    print(f"Processando {len(tasks)} chunk in parallelo...")
    results = dask.compute(*tasks)

    # Combina risultati - OTTIMIZZATO: accumula solo gli indici e valori ritornati
    count_1_total = np.zeros((ysize_500m, xsize_500m), dtype=np.uint32)
    total_total = np.zeros((ysize_500m, xsize_500m), dtype=np.uint32)

    for y_indices, x_indices, count_1_values, total_values in results:
        if len(y_indices) > 0:  # Se il tile aveva dati validi
            np.add.at(total_total, (y_indices, x_indices), total_values)
            np.add.at(count_1_total, (y_indices, x_indices), count_1_values)

    # Calcola percentuali come interi (0-100) per risparmiare spazio
    percentage = np.where(
        total_total > 0,
        ((count_1_total.astype(np.float32) / total_total.astype(np.float32)) * 100).astype(np.uint8),
        0
    ).astype(np.uint8)

    drv = gdal.GetDriverByName("GTiff")
    ds_out = drv.Create(
        output_500m, xsize_500m, ysize_500m, 1, gdal.GDT_Byte,
        options=["COMPRESS=LZW", "TILED=YES", "BLOCKXSIZE=512", "BLOCKYSIZE=512"]
    )
    ds_out.SetGeoTransform(gt_500m)
    ds_out.SetProjection(proj_500m)
    band_out = ds_out.GetRasterBand(1)
    band_out.SetNoDataValue(255)

    block_size = 512
    for y_out in range(0, ysize_500m, block_size):
        h = min(block_size, ysize_500m - y_out)
        for x_out in range(0, xsize_500m, block_size):
            w = min(block_size, xsize_500m - x_out)
            band_out.WriteArray(
                percentage[y_out:y_out + h, x_out:x_out + w],
                x_out, y_out
            )

    band_out.FlushCache()
    ds_out = None
    print(f"Output creato: {output_500m}")

def calcola_percentuale_zonal(raster_10m, raster_500m_template, output_500m):
    """
    Per ogni cella del raster 500m esistente, calcola la percentuale
    di pixel 10m (valore 1) che ricadono all'interno di quella cella.

    Il raster output avrà:
    - Stessa geotrasformazione del raster_500m_template
    - Stesse dimensioni del raster_500m_template
    - Valori: percentuale (0-100) o -1 se nessun pixel 10m
    """

    # Apri i raster
    ds_10m = gdal.Open(raster_10m, gdal.GA_ReadOnly)
    band_10m = ds_10m.GetRasterBand(1)
    gt_10m = ds_10m.GetGeoTransform()
    proj_10m = ds_10m.GetProjection()
    xsize_10m = ds_10m.RasterXSize
    ysize_10m = ds_10m.RasterYSize

    ds_500m_template = gdal.Open(raster_500m_template, gdal.GA_ReadOnly)
    gt_500m = ds_500m_template.GetGeoTransform()
    proj_500m = ds_500m_template.GetProjection()
    xsize_500m = ds_500m_template.RasterXSize
    ysize_500m = ds_500m_template.RasterYSize
    ds_500m_template = None

    # Crea il raster output con IDENTICA geotrasformazione del 500m
    drv = gdal.GetDriverByName("GTiff")
    ds_out = drv.Create(
        output_500m, xsize_500m, ysize_500m, 1, gdal.GDT_Byte,
        options=[
            "COMPRESS=LZW",
            "TILED=YES",
            "BLOCKXSIZE=8192",
            "BLOCKYSIZE=8192",
            "BIGTIFF=IF_SAFER"
        ]
    )

    ds_out.SetGeoTransform(gt_500m)  # Usa la geotrasformazione del 500m
    ds_out.SetProjection(proj_500m)
    band_out = ds_out.GetRasterBand(1)
    band_out.SetNoDataValue(255)

    # Estrai parametri geotrasformazione
    x_min_500m, px_500m, _, y_max_500m, _, py_500m = gt_500m
    x_min_10m, px_10m, _, y_max_10m, _, py_10m = gt_10m

    # Array di accumulo per statistiche
    count_1 = np.zeros((ysize_500m, xsize_500m), dtype=np.uint32)
    total = np.zeros((ysize_500m, xsize_500m), dtype=np.uint32)

    # Leggi il raster 10m per blocchi (efficiente in RAM)
    block_size = 8192

    for y_10_start in range(0, ysize_10m, block_size):
        h = min(block_size, ysize_10m - y_10_start)
        print('ciclo start : ' + str(datetime.datetime.now()))
        for x_10_start in range(0, xsize_10m, block_size):
            w = min(block_size, xsize_10m - x_10_start)

            # Leggi il blocco 10m
            data_10m = band_10m.ReadAsArray(x_10_start, y_10_start, w, h)

            # Crea matrici di coordinate per questo blocco
            x_indices = np.arange(x_10_start, x_10_start + w)
            y_indices = np.arange(y_10_start, y_10_start + h)
            x_mesh, y_mesh = np.meshgrid(x_indices, y_indices)

            # Converti coordinate pixel a coordinate geografiche (centro pixel)
            x_geo = x_min_10m + (x_mesh + 0.5) * px_10m
            y_geo = y_max_10m + (y_mesh + 0.5) * py_10m

            # Converti coordinate geografiche a indici del raster 500m
            x_500_idx = np.floor((x_geo - x_min_500m) / px_500m).astype(int)
            y_500_idx = np.floor((y_geo - y_max_500m) / py_500m).astype(int)

            # Maschera: solo pixel 10m che ricadono dentro il raster 500m
            valid_mask = (x_500_idx >= 0) & (x_500_idx < xsize_500m) & \
                         (y_500_idx >= 0) & (y_500_idx < ysize_500m)

            # Indici validi
            x_valid = x_500_idx[valid_mask]
            y_valid = y_500_idx[valid_mask]
            data_valid = data_10m[valid_mask]

            # Accumula conteggi per ogni cella 500m
            np.add.at(total, (y_valid, x_valid), 1)
            np.add.at(count_1, (y_valid, x_valid), (data_valid == 1).astype(np.float32))

        print(f"Accumulazione per x, y: {x_10_start}x{y_10_start}")
        print('ciclo stop : ' + str(datetime.datetime.now()))
    print(f"Accumulazione completata. Raster 500m: {xsize_500m}x{ysize_500m}")

    # Calcola percentuali come interi (0-100) per risparmiare spazio
    percentage = np.where(
        total > 0,
        ((count_1.astype(np.float32) / total.astype(np.float32)) * 100).astype(np.uint8),
        0  # NoData se nessun pixel 10m dentro la cella 500m
    ).astype(np.uint8)

    # Scrivi il risultato per blocchi
    for y_out in range(0, ysize_500m, block_size):
        h = min(block_size, ysize_500m - y_out)
        for x_out in range(0, xsize_500m, block_size):
            w = min(block_size, xsize_500m - x_out)
            band_out.WriteArray(
                percentage[y_out:y_out + h, x_out:x_out + w],
                x_out, y_out
            )

    band_out.FlushCache()
    ds_10m = None
    ds_out = None

    print(f"Output creato: {output_500m}")
    print(f"Geotrasformazione preservata dal raster 500m originale")

def create_afi_from_mask(raster_10m, raster_500m_template, output_500m):
    """
    Calcola percentuale di copertura usando gdal.Translate con resampling Average.

    VANTAGGI:
    - Molto più veloce (C++ nativo vs Python loops)
    - Codice più semplice (~15 righe vs ~200)
    - Memoria gestita automaticamente da GDAL
    - Parallelizzazione automatica

    LIMITAZIONI:
    - Richiede che i raster siano nello stesso CRS
    - Funziona meglio se i raster sono già allineati o quasi
    - La precisione dipende dall'algoritmo Average di GDAL

    Args:
        raster_10m: Raster binario (0/1) a 10m di risoluzione
        raster_500m_template: Raster template per ottenere risoluzione/extent target
        output_500m: Path del file di output
    """
    # Apri il template 500m per ottenere parametri target
    ds_template = gdal.Open(raster_500m_template, gdal.GA_ReadOnly)
    gt_template = ds_template.GetGeoTransform()
    proj_template = ds_template.GetProjection()
    xsize_template = ds_template.RasterXSize
    ysize_template = ds_template.RasterYSize

    # Calcola extent del template
    x_min = gt_template[0]
    y_max = gt_template[3]
    x_max = x_min + xsize_template * gt_template[1]
    y_min = y_max + ysize_template * gt_template[5]
    ds_template = None

    # Resample da 10m a 500m usando Average
    # Per valori binari 0/1, Average restituisce la frazione (0.0-1.0)
    # scaleParams la converte in percentuale (0-100)
    warp_options = gdal.WarpOptions(
        format='GTiff',
        outputBounds=[x_min, y_min, x_max, y_max],  # Usa extent del template
        xRes=abs(gt_template[1]),  # 500m
        yRes=abs(gt_template[5]),  # 500m
        resampleAlg=gdal.GRA_Average,     # CHIAVE: calcola la media dei pixel 10m
        outputType=gdal.GDT_Float32,  # Output come Byte (0-255)
        # scaleParams=[[0, 1, 0, 100]],  # Scala da [0.0-1.0] a [0-100]
        # outputSRS=proj_template,   # Usa stesso CRS del template
        dstSRS=proj_template,
        creationOptions=[
            'COMPRESS=LZW',
            'TILED=YES',
            'BLOCKXSIZE=4096',
            'BLOCKYSIZE=4096',
            'BIGTIFF=IF_SAFER'
        ],
        targetAlignedPixels=True
    )
    translate_options = gdal.TranslateOptions(
        format='GTiff',
        outputType=gdal.GDT_Byte,  # Often needed when scaling to 0-255 range
        scaleParams=[[0, 1, 0, 100]]  # Apply the scaling
    )
    temp_ds = gdal.Warp(output_500m[:-4] + '_temp_.tif', raster_10m, options=warp_options)


    result_ds = gdal.Translate(destName=output_500m, srcDS=temp_ds, options=translate_options)
    temp_ds = None
    # Imposta NoData value
    if result_ds:
        band = result_ds.GetRasterBand(1)
        band.SetNoDataValue(255)
        band.FlushCache()
        result_ds = None

    print(f"Output VRT creato: {output_500m}")
    print(f"Metodo: gdal.Translate con Average resampling")

def calcualte_afi_aligned(raster_10m, output_500m):

    """
    Upscaling da 10m a 500m usando media
    Per raster binario: media * 100 = percentuale // valido solo se i due raster sono già allineati.
    """

    # Fattore di upscaling: 500/10 = 50
    options = gdal.TranslateOptions(
        format='GTiff',
        xRes=500,  # nuova risoluzione
        yRes=500,
        resampleAlg='Average',  # calcola media
        creationOptions=[
            'COMPRESS=LZW',
            'TILED=YES',
            'BLOCKXSIZE=4096',
            'BLOCKYSIZE=4096',
            "BIGTIFF=IF_SAFER"
        ]
    )

    gdal.Translate(output_500m, raster_10m, options=options)
    print(f"Raster upscalato a {output_500m}")

def riclassifica_crop_mask(input_file, output_file, crop_id, block_size=4096):
    """
    Riclassifica un crop mask usando processing per blocchi per ridurre RAM
    """

    # Apri il dataset di input
    ds_in = gdal.Open(input_file, gdal.GA_ReadOnly)
    if ds_in is None:
        raise Exception(f"Non posso aprire {input_file}")

    band_in = ds_in.GetRasterBand(1)

    # Prendi geotrasformazione e proiezione
    gt = ds_in.GetGeoTransform()
    proj = ds_in.GetProjection()
    xsize = ds_in.RasterXSize
    ysize = ds_in.RasterYSize
    # Crea il dataset di output
    drv = gdal.GetDriverByName("GTiff")
    ds_out = drv.Create(
        output_file,
        xsize, ysize, 1,
        gdal.GDT_Byte,
        options=[
            "COMPRESS=LZW",
            "TILED=YES",
            "BLOCKXSIZE=4096",
            "BLOCKYSIZE=4096",
            "BIGTIFF=IF_SAFER"
        ]
    )

    ds_out.SetGeoTransform(gt)
    ds_out.SetProjection(proj)
    band_out = ds_out.GetRasterBand(1)

    # Processa per blocchi
    for y in range(0, ysize, block_size):
        h = min(block_size, ysize - y)

        for x in range(0, xsize, block_size):
            w = min(block_size, xsize - x)
            # Leggi blocco

            data = band_in.ReadAsArray(x, y, w, h)
            # Riclassifica (crop_id -> 1, resto -> 0)
            # print(str(datetime.datetime.now()) + ' -- Riclassifico...')
            binary_data = np.where(data == crop_id, 1, 0).astype(np.uint8)
            # Scrivi blocco
            # print(str(datetime.datetime.now()) + ' -- Scrivo il blocco...')
            band_out.WriteArray(binary_data, x, y)
            # print(str(datetime.datetime.now()) + ' -- Chiudo il blocco...')
        print(str(datetime.datetime.now()) + ' -- Chiudo il blocco: ' + str(x) + ', ' + str(y) + ' - ' + str(
            w) + ', ' + str(h))
    band_out.FlushCache()
    band_out = None
    ds_in = None
    ds_out = None

for yr in range(2022, 2023):

    for key, value in crop_type_codes.items():
        # Riclassifica la crop type 1/0
        # print(str(datetime.datetime.now()) + ' -- Processo il crop: ' + str(key) + ' -- id: ' + str(value))
        # riclassifica_crop_mask(input_file, output_path + os.sep + str(value) + '.tif', crop_id=value)
        # print(str(datetime.datetime.now()) + ' -- Finito processo del crop: ' + str(key) + ' -- id: ' + str(value)
        # OPZIONE 1: Metodo Gdal (molto più veloce, più semplice, richiede allineamento)
        output_lc_dir = "LC_" + str(yr)
        # output_lc_dir = "LC_" + str(2023)
        create_afi_from_mask(
            input_path + os.sep + output_lc_dir + os.sep + str(value) + '_crop.tif',
            workspace_input_pheno_eur + os.sep + 'active_01.tif',
            input_path + os.sep + output_lc_dir + os.sep + 'AFI' + os.sep + 'AFI_' + str(value) + '.tif'
        )

    # OPZIONE 2: Metodo Dask (parallelizzato, preciso, gestisce disallineamenti)
    # calcola_percentuale_dask(
    #     output_path + os.sep + str(value) + '.tif',
    #     workspace_input_pheno_eur + os.sep + 'active_01.tif',
    #     afi_output_path + os.sep + 'AFI_' + str(value) + '.tif'
    # )

    # OPZIONE 3: Metodo Zonal (single-threaded, più lento ma preciso)
    # calcola_percentuale_zonal(
    #     output_path + os.sep + str(value) + '.tif',
    #     workspace_input_pheno_eur + os.sep + 'active_01.tif',
    #     afi_output_path + os.sep + 'AFI_' + str(value) + '.tif'
    # )
