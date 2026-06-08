"""
Script per creare un mosaico da tiles Sentinel-2 (10m) ricampionati a 500m
Usa rasterio, rioxarray e numpy per processare l'extent europeo
"""

import os
import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.io import MemoryFile
import rioxarray
import xarray as xr
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Sentinel2Mosaic:
    def __init__(self, tiles_directory, output_path, target_resolution=500):
        """
        Inizializza il mosaicatore
        
        Args:
            tiles_directory: directory contenente i file .tif (tiles)
            output_path: percorso del file mosaico di output
            target_resolution: risoluzione target in metri (default 500)
        """
        self.tiles_dir = tiles_directory
        self.output_path = output_path
        self.target_resolution = target_resolution
        self.source_resolution = 10  # Sentinel-2 è 10m
        self.resample_factor = target_resolution / self.source_resolution
        
    def get_tile_files(self):
        """Recupera tutti i file .tif dalla directory"""
        tile_files = list(Path(self.tiles_dir).glob("**/*.tif"))
        logger.info(f"Trovati {len(tile_files)} tiles")
        return tile_files
    
    def resample_tile(self, tile_path):
        """
        Ricampiona un singolo tile da 10m a 500m
        
        Args:
            tile_path: percorso del tile
            
        Returns:
            dataset rioxarray ricampionato
        """
        try:
            # Leggi il tile con rioxarray
            ds = rioxarray.open_rasterio(tile_path)
            
            # Calcola le nuove dimensioni
            new_height = int(ds.sizes['y'] / self.resample_factor)
            new_width = int(ds.sizes['x'] / self.resample_factor)
            
            # Ricampiona usando interpolazione bilineare
            ds_resampled = ds.rio.reproject(
                ds.rio.crs,
                shape=(ds.sizes[0], new_height, new_width),
                resampling=rasterio.enums.Resampling.bilinear
            )
            
            logger.info(f"Ricampionato {Path(tile_path).name}: "
                       f"{ds.sizes['x']}x{ds.sizes['y']} -> "
                       f"{new_width}x{new_height}")
            
            return ds_resampled
            
        except Exception as e:
            logger.error(f"Errore nel ricampionamento di {tile_path}: {e}")
            return None
    
    def merge_tiles(self, tiles_list):
        """
        Unisce i tiles ricampionati in un unico mosaico
        
        Args:
            tiles_list: lista di percorsi dei tiles
            
        Returns:
            array mosaico e coordinate geospaziali
        """
        logger.info("Inizio merge dei tiles...")
        
        src_files = []
        try:
            # Apri tutti i tiles
            for tile_path in tiles_list:
                src = rasterio.open(tile_path)
                src_files.append(src)
            
            # Unisci usando rasterio.merge
            mosaic_array, out_transform = merge(src_files)
            
            # Recupera il CRS dal primo file
            out_crs = src_files[0].crs
            
            logger.info(f"Merge completato. Dimensioni finali: {mosaic_array.shape}")
            
            return mosaic_array, out_transform, out_crs
            
        finally:
            # Chiudi tutti i file
            for src in src_files:
                src.close()
    
    def create_mosaic_method1_rasterio(self):
        """
        Metodo 1: Ricampioniamo durante il merge usando rasterio
        Più veloce ma meno flessibile
        """
        logger.info("Creazione mosaico - Metodo 1 (rasterio direct)")
        
        tile_files = self.get_tile_files()
        if not tile_files:
            raise ValueError("Nessun file .tif trovato nella directory")
        
        src_files = []
        try:
            # Apri tutti i tiles
            for tile_path in tile_files:
                src = rasterio.open(tile_path)
                src_files.append(src)
            
            # Merge dei tiles originali
            mosaic_array, out_transform = merge(src_files)
            out_crs = src_files[0].crs
            
            # Ricampioniamo il mosaico risultante
            logger.info(f"Ricampionamento finale da {self.source_resolution}m a {self.target_resolution}m...")
            
            new_height = int(mosaic_array.shape[1] / self.resample_factor)
            new_width = int(mosaic_array.shape[2] / self.resample_factor)
            
            # Ricampioniamo ogni banda
            resampled_mosaic = np.zeros(
                (mosaic_array.shape[0], new_height, new_width),
                dtype=mosaic_array.dtype
            )
            
            # Usa scipy per il ricampionamento
            from scipy.ndimage import zoom
            for i in range(mosaic_array.shape[0]):
                resampled_mosaic[i] = zoom(
                    mosaic_array[i],
                    1/self.resample_factor,
                    order=1  # Interpolazione bilineare
                )
            
            # Aggiorna il transform
            new_transform = rasterio.transform.Affine(
                self.target_resolution, 0, out_transform.c,
                0, -self.target_resolution, out_transform.f
            )
            
            # Salva il mosaico
            self._save_mosaic(resampled_mosaic, new_transform, out_crs)
            
            return resampled_mosaic, new_transform, out_crs
            
        finally:
            for src in src_files:
                src.close()
    
    def create_mosaic_method2_xarray(self):
        """
        Metodo 2: Usa xarray per gestione più flessibile
        Migliore per extent grandi (come l'Europa)
        """
        logger.info("Creazione mosaico - Metodo 2 (xarray - memory efficient)")
        
        tile_files = self.get_tile_files()
        if not tile_files:
            raise ValueError("Nessun file .tif trovato nella directory")
        
        # Leggi e ricampioniamo ogni tile singolarmente
        resampled_tiles = []
        for tile_path in tile_files:
            ds_resampled = self.resample_tile(tile_path)
            if ds_resampled is not None:
                resampled_tiles.append(ds_resampled)
        
        if not resampled_tiles:
            raise ValueError("Nessun tile è stato ricampionato con successo")
        
        # Crea un dataset concatenato
        logger.info("Concatenazione dei tiles ricampionati...")
        combined = xr.combine_by_coords(resampled_tiles)
        
        # Salva usando rioxarray
        logger.info(f"Salvataggio mosaico in {self.output_path}...")
        combined.rio.to_raster(self.output_path)
        
        return combined
    
    def _save_mosaic(self, mosaic_array, transform, crs):
        """Salva il mosaico in formato GeoTIFF"""
        logger.info(f"Salvataggio mosaico in {self.output_path}...")
        
        profile = {
            'driver': 'GTiff',
            'dtype': mosaic_array.dtype,
            'height': mosaic_array.shape[1],
            'width': mosaic_array.shape[2],
            'count': mosaic_array.shape[0],
            'crs': crs,
            'transform': transform,
            'compress': 'lzw',  # Compressione
            'BIGTIFF': 'YES',  # Per file grandi
        }
        
        with rasterio.open(self.output_path, 'w', **profile) as dst:
            dst.write(mosaic_array)
        
        logger.info(f"Mosaico salvato: {self.output_path}")


def main():
    """
    Esempio di utilizzo
    """
    
    # Configurazione
    TILES_DIR = "./sentinel2_tiles"  # Directory con i .tif
    OUTPUT_MOSAIC = "./mosaic_500m.tif"
    TARGET_RESOLUTION = 500  # metri
    
    # Crea il mosaicatore
    mosaic_creator = Sentinel2Mosaic(
        tiles_directory=TILES_DIR,
        output_path=OUTPUT_MOSAIC,
        target_resolution=TARGET_RESOLUTION
    )
    
    # Metodo 1: veloce, ottimo per extent non troppo grandi
    # result = mosaic_creator.create_mosaic_method1_rasterio()
    
    # Metodo 2: memory-efficient, migliore per Europe continentale
    result = mosaic_creator.create_mosaic_method2_xarray()
    
    logger.info("Processo completato!")


if __name__ == "__main__":
    main()
