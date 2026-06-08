"""
Script per estrarre una serie di file ZIP da una directory di input 
in una directory di output.

Utilizzo:
    python extract_zips.py --input ./zips --output ./extracted
    python extract_zips.py -i ./zips -o ./extracted --verbose
"""

import os
import zipfile
import argparse
import logging
from pathlib import Path
from datetime import datetime
import sys

# Configurazione logging
def setup_logging(verbose=False):
    """Configura il logging"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    return logging.getLogger(__name__)


class ZipExtractor:
    def __init__(self, input_dir, output_dir, verbose=False, 
                 preserve_structure=True, overwrite=False):
        """
        Inizializza l'estrattore di zip
        
        Args:
            input_dir: directory contenente i file .zip
            output_dir: directory di destinazione
            verbose: stampa messaggi dettagliati
            preserve_structure: mantiene la struttura delle cartelle degli zip
            overwrite: sovrascrive i file esistenti
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.preserve_structure = preserve_structure
        self.overwrite = overwrite
        self.logger = setup_logging(verbose)
        
        # Validazioni
        if not self.input_dir.exists():
            raise ValueError(f"Directory input non esiste: {input_dir}")
        
        if not self.input_dir.is_dir():
            raise ValueError(f"Input non è una directory: {input_dir}")
        
        # Crea la directory di output se non esiste
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"Directory output: {self.output_dir}")
    
    def get_zip_files(self):
        """Recupera tutti i file .zip dalla directory di input"""
        zip_files = list(self.input_dir.glob("*.zip"))
        self.logger.info(f"Trovati {len(zip_files)} file ZIP")
        return zip_files
    
    def get_zip_files_recursive(self):
        """Recupera tutti i file .zip ricorsivamente"""
        zip_files = list(self.input_dir.glob("**/*.zip"))
        self.logger.info(f"Trovati {len(zip_files)} file ZIP (ricorsivo)")
        return zip_files
    
    def is_valid_zip(self, zip_path):
        """Verifica se il file zip è valido"""
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                is_valid = zip_ref.testzip() is None
            return is_valid
        except zipfile.BadZipFile:
            return False
        except Exception as e:
            self.logger.error(f"Errore nella validazione di {zip_path}: {e}")
            return False
    
    def extract_single_zip(self, zip_path):
        """
        Estrae un singolo file zip
        
        Args:
            zip_path: percorso del file zip
            
        Returns:
            (success, num_files, total_size)
        """
        try:
            # Valida il file
            if not self.is_valid_zip(zip_path):
                self.logger.warning(f"File ZIP non valido: {zip_path}")
                return False, 0, 0
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # Determina la directory di estrazione
                if self.preserve_structure:
                    # Crea una sottodirectory con il nome dello zip
                    extract_path = self.output_dir / zip_path.stem
                else:
                    extract_path = self.output_dir
                
                extract_path.mkdir(parents=True, exist_ok=True)
                
                # Estrai i file
                file_count = 0
                total_size = 0
                
                for file_info in zip_ref.filelist:
                    try:
                        # Controlla se il file esiste
                        target_path = extract_path / file_info.filename
                        
                        if target_path.exists() and not self.overwrite:
                            self.logger.debug(f"File esiste (non sovrascritto): {file_info.filename}")
                            continue
                        
                        # Estrai il file
                        zip_ref.extract(file_info, extract_path)
                        file_count += 1
                        total_size += file_info.file_size
                        
                    except Exception as e:
                        self.logger.error(f"Errore nell'estrazione di {file_info.filename}: {e}")
                        continue
                
                self.logger.info(f"✓ {zip_path.name}: {file_count} file estratti "
                               f"({total_size / (1024*1024):.2f} MB)")
                
                return True, file_count, total_size
        
        except Exception as e:
            self.logger.error(f"Errore nell'estrazione di {zip_path}: {e}")
            return False, 0, 0
    
    def extract_all(self, recursive=False):
        """
        Estrae tutti i file zip
        
        Args:
            recursive: cerca zip ricorsivamente
            
        Returns:
            dizionario con statistiche di estrazione
        """
        self.logger.info("Inizio estrazione dei file ZIP...")
        
        # Recupera i file zip
        if recursive:
            zip_files = self.get_zip_files_recursive()
        else:
            zip_files = self.get_zip_files()
        
        if not zip_files:
            self.logger.warning("Nessun file ZIP trovato!")
            return {
                'total_zips': 0,
                'successful': 0,
                'failed': 0,
                'total_files': 0,
                'total_size_mb': 0
            }
        
        # Estrai i file
        stats = {
            'total_zips': len(zip_files),
            'successful': 0,
            'failed': 0,
            'total_files': 0,
            'total_size_mb': 0,
            'failed_files': []
        }
        
        for idx, zip_path in enumerate(zip_files, 1):
            self.logger.info(f"[{idx}/{len(zip_files)}] Estrazione: {zip_path.name}")
            
            success, file_count, total_size = self.extract_single_zip(zip_path)
            
            if success:
                stats['successful'] += 1
                stats['total_files'] += file_count
                stats['total_size_mb'] += total_size / (1024*1024)
            else:
                stats['failed'] += 1
                stats['failed_files'].append(zip_path.name)
        
        return stats
    
    def print_summary(self, stats):
        """Stampa il riassunto dell'estrazione"""
        print("\n" + "="*60)
        print("RIASSUNTO ESTRAZIONE ZIP")
        print("="*60)
        print(f"Total ZIP files: {stats['total_zips']}")
        print(f"Successful: {stats['successful']}")
        print(f"Failed: {stats['failed']}")
        print(f"Total files extracted: {stats['total_files']}")
        print(f"Total size: {stats['total_size_mb']:.2f} MB")
        
        if stats['failed_files']:
            print(f"\nFailed files:")
            for file in stats['failed_files']:
                print(f"  - {file}")
        
        print("="*60 + "\n")


def main():
    """Funzione principale"""
    parser = argparse.ArgumentParser(
        description='Estrai file ZIP da una directory a un\'altra',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Esempi di utilizzo:
  python extract_zips.py -i ./zips -o ./extracted
  python extract_zips.py --input ./zips --output ./extracted --verbose
  python extract_zips.py -i ./zips -o ./extracted --recursive
  python extract_zips.py -i ./zips -o ./extracted --no-preserve-structure
  python extract_zips.py -i ./zips -o ./extracted --overwrite
        """
    )
    
    parser.add_argument(
        '-i', '--input',
        required=True,
        help='Directory contenente i file ZIP'
    )
    
    parser.add_argument(
        '-o', '--output',
        required=True,
        help='Directory di destinazione'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Stampa messaggi dettagliati'
    )
    
    parser.add_argument(
        '-r', '--recursive',
        action='store_true',
        help='Cerca file ZIP ricorsivamente'
    )
    
    parser.add_argument(
        '--no-preserve-structure',
        action='store_true',
        help='Estrai direttamente nella directory di output senza sottodirectory'
    )
    
    parser.add_argument(
        '--overwrite',
        action='store_true',
        help='Sovrascrive i file esistenti'
    )
    
    args = parser.parse_args()
    
    try:
        # Crea l'estrattore
        extractor = ZipExtractor(
            input_dir=args.input,
            output_dir=args.output,
            verbose=args.verbose,
            preserve_structure=not args.no_preserve_structure,
            overwrite=args.overwrite
        )
        
        # Estrai i file
        stats = extractor.extract_all(recursive=args.recursive)
        
        # Stampa il riassunto
        extractor.print_summary(stats)
        
        # Ritorna il codice di uscita appropriato
        sys.exit(0 if stats['failed'] == 0 else 1)
    
    except Exception as e:
        logging.error(f"Errore: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
