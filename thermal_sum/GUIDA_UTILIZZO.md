# Guida: Mosaico Sentinel-2 a 500m in Python

## Installazione Dipendenze

```bash
pip install rasterio rioxarray xarray numpy scipy gdal
```

Se hai problemi con GDAL, usa conda:
```bash
conda install -c conda-forge rasterio rioxarray xarray scipy gdal
```

## Utilizzo Base

```python
from sentinel2_mosaic import Sentinel2Mosaic

# Crea il mosaicatore
mosaic = Sentinel2Mosaic(
    tiles_directory="./sentinel2_tiles",
    output_path="./mosaic_500m.tif",
    target_resolution=500
)

# Metodo 1: Veloce (meno di 100GB di dati)
mosaic.create_mosaic_method1_rasterio()

# Oppure Metodo 2: Memory-efficient (ideale per Europa)
mosaic.create_mosaic_method2_xarray()
```

## Due Metodi Disponibili

### Metodo 1 - `create_mosaic_method1_rasterio()`
- **Pro**: Veloce, esecuzione diretta
- **Contro**: Carica tutto in memoria
- **Consigliato per**: Dataset < 100GB, extent limitati
- **Tempo**: Più veloce (~2-3x)

### Metodo 2 - `create_mosaic_method2_xarray()`
- **Pro**: Memory-efficient, gestisce file grandi
- **Contro**: Leggermente più lento
- **Consigliato per**: Europa continentale, dataset > 100GB
- **Tempo**: Leggermente più lento ma scalabile

**Per l'Europa continentale ti consiglio il Metodo 2**

## Considerazioni Pratiche

### Struttura Directory Input
```
sentinel2_tiles/
├── tile_001.tif
├── tile_002.tif
├── tile_003.tif
└── ...
```

### Formato Output
- Formato: GeoTIFF
- Compressione: LZW (riduce ~70% della dimensione)
- Georeferenziamento: Preservato
- Proiezione: Stessa dell'input (tipicamente EPSG:32633 o simile per Sentinel-2)

### Ricampionamento
- Metodo: Interpolazione bilineare (order=1)
- Fattore: da 10m a 500m (fattore 50)
- Alternativa: puoi cambiare `order=3` per cubica (più lenta ma più liscia)

## Stima Risorse

Per l'extent europeo (~ 10.5 milioni di km²):

| Risoluzione | Pixel | Dimensione (1 banda) | Dimensione (4 bande) |
|------------|-------|----------------------|----------------------|
| 10m (originale) | 1.05 × 10^15 | ~1 PB | ~4 PB |
| 500m (output) | 4.2 × 10^12 | ~4 TB | ~16 TB |

**Nota**: In pratica i tuoi tiles Sentinel-2 non copriranno tutta l'Europa, quindi le dimensioni saranno minori.

## Ottimizzazioni Possibili

### 1. Ricampionamento Parallelo
Se vuoi velocizzare il Metodo 1, puoi ricampionare i tiles in parallelo:

```python
from multiprocessing import Pool

def resample_single_tile(tile_path):
    mosaic = Sentinel2Mosaic(".", ".")
    return mosaic.resample_tile(tile_path)

tile_files = mosaic.get_tile_files()
with Pool(processes=8) as pool:
    resampled = pool.map(resample_single_tile, tile_files)
```

### 2. Chunking Geografico
Per dataset enorme, dividi in aree geografiche:

```python
# Processa prima i tiles dell'Italia, poi Francia, ecc.
areas = {
    'italia': './tiles_italy/',
    'francia': './tiles_france/',
}

for area, directory in areas.items():
    mosaic = Sentinel2Mosaic(directory, f"mosaic_{area}_500m.tif", 500)
    mosaic.create_mosaic_method2_xarray()
```

### 3. Compressione Variabile
Nel file, cambia `'compress': 'lzw'` con:
- `'compress': 'DEFLATE'` - migliore compressione (~75%)
- `'compress': 'ZSTD'` - veloce e buono (~70%, moderno)

## Alternativa: GDAL Command Line

Se preferisci non usare Python, puoi fare tutto con GDAL:

```bash
# Merge dei tiles
gdal_merge.py -o tiles_merged.tif tiles/*.tif

# Ricampionamento a 500m
gdalwarp -tr 500 500 -r bilinear tiles_merged.tif mosaic_500m.tif

# Con compressione
gdalwarp -tr 500 500 -r bilinear -co COMPRESS=DEFLATE \
         -co BIGTIFF=YES tiles_merged.tif mosaic_500m.tif
```

## Troubleshooting

### Errore: "Memory Error"
- Usa il Metodo 2 (xarray)
- Processa per area geografica (chunking)
- Aumenta swap del sistema

### Output file non georeferenziato
- Verifica che i tiles input abbiano CRS
- Aggiungi `--co TILED=YES` per migliori prestazioni

### Ricampionamento lento
- Riduci `order` da 3 a 1 (meno smooth ma più veloce)
- Usa compressione 'LZW' (veloce)
- Ricampioniamo parallelo (vedi sezione Ottimizzazioni)

## Validazione Output

```python
import rasterio

# Leggi il mosaico per verificarlo
with rasterio.open("mosaic_500m.tif") as src:
    print(f"Bounds: {src.bounds}")
    print(f"Shape: {src.shape}")
    print(f"Resolution: {src.res}")
    print(f"CRS: {src.crs}")
    print(f"Data type: {src.dtypes}")
```

## Prossimi Passi

1. Visualizza con QGIS o leaflet
2. Analizza le bande (NDVI, ecc.)
3. Clip su aree di interesse
4. Esporta in Parquet per DuckDB (vedi diskussione precedente)

Buon lavoro!
