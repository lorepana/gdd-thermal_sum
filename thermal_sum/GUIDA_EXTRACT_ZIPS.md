# Guida: Script di Estrazione File ZIP

## Installazione

Non richiede dipendenze esterne - usa le librerie standard di Python:
- `zipfile` (built-in)
- `pathlib` (built-in)
- `argparse` (built-in)

## Utilizzo Base

### Comando Semplice
```bash
python extract_zips.py -i ./zips -o ./extracted
```

Estrae tutti i file `.zip` dalla directory `./zips` a `./extracted`, creando una sottodirectory per ogni zip.

### Con Output Verboso
```bash
python extract_zips.py -i ./zips -o ./extracted --verbose
```

Mostra dettagli di ogni file estratto.

## Opzioni Disponibili

| Opzione | Short | Descrizione |
|---------|-------|-------------|
| `--input` | `-i` | **Obbligatorio** - Directory con i file ZIP |
| `--output` | `-o` | **Obbligatorio** - Directory di destinazione |
| `--verbose` | `-v` | Mostra messaggi dettagliati |
| `--recursive` | `-r` | Cerca file ZIP ricorsivamente |
| `--no-preserve-structure` | | Estrai direttamente senza sottodirectory |
| `--overwrite` | | Sovrascrive i file esistenti |

## Esempi Pratici

### 1. Estrazione Ricorsiva
```bash
python extract_zips.py -i ./data -o ./output --recursive
```
Cerca file `.zip` in tutte le sottodirectory di `./data`.

### 2. Estrazione Flat
```bash
python extract_zips.py -i ./zips -o ./output --no-preserve-structure
```
Estrae tutto nella stessa directory senza creare sottodirectory.

### 3. Sovrascrittura dei File
```bash
python extract_zips.py -i ./zips -o ./output --overwrite
```
Se un file esiste già, lo sovrascrive.

### 4. Combinazioni
```bash
python extract_zips.py -i ./zips -o ./output -v -r --overwrite
```
- `-v`: output verboso
- `-r`: ricerca ricorsiva
- `--overwrite`: sovrascrive i file

## Comportamento dello Script

### Struttura di Default (con `--preserve-structure`)
```
zips/
├── file1.zip      →  extracted/file1/*.../
├── file2.zip      →  extracted/file2/*.../
└── file3.zip      →  extracted/file3/*.../
```

### Struttura Flat (con `--no-preserve-structure`)
```
zips/
├── file1.zip      →  extracted/*../
├── file2.zip      →  extracted/*../
└── file3.zip      →  extracted/*../
```

## Validazione

Lo script effettua automaticamente:
- ✓ Validazione dell'integrità dei file ZIP
- ✓ Creazione della directory di output se non esiste
- ✓ Gestione dei conflitti di nomi
- ✓ Logging dettagliato con timestamp

## Output e Log

Esempio di output:
```
2025-01-15 10:30:45 - INFO - Directory output: ./output
2025-01-15 10:30:45 - INFO - Trovati 3 file ZIP
2025-01-15 10:30:45 - INFO - Inizio estrazione dei file ZIP...
2025-01-15 10:30:45 - INFO - [1/3] Estrazione: archive1.zip
2025-01-15 10:30:46 - INFO - ✓ archive1.zip: 45 file estratti (120.34 MB)
2025-01-15 10:30:46 - INFO - [2/3] Estrazione: archive2.zip
2025-01-15 10:30:47 - INFO - ✓ archive2.zip: 32 file estratti (89.12 MB)
...
============================================================
RIASSUNTO ESTRAZIONE ZIP
============================================================
Total ZIP files: 3
Successful: 3
Failed: 0
Total files extracted: 120
Total size: 256.78 MB
============================================================
```

## Codici di Uscita

- `0`: Tutte le estrazioni completate con successo
- `1`: Almeno un'estrazione ha fallito

Utile per script bash:
```bash
python extract_zips.py -i ./zips -o ./output
if [ $? -eq 0 ]; then
    echo "Estrazione completata"
else
    echo "Errori durante l'estrazione"
fi
```

## Gestione Errori

Lo script gestisce automaticamente:
- File ZIP corrotti
- Directory di input che non esiste
- Permessi insufficienti
- File incompleti

Ogni errore viene loggato con dettagli.

## Utilizzo Programmatico

Puoi importare lo script in un altro programma Python:

```python
from extract_zips import ZipExtractor

extractor = ZipExtractor(
    input_dir="./zips",
    output_dir="./output",
    verbose=True,
    preserve_structure=True,
    overwrite=False
)

stats = extractor.extract_all(recursive=False)
print(f"Estratti {stats['total_files']} file")
```

## Performance

Per un grande numero di file zip:

1. **Ricerca Ricorsiva**: Più lenta ma troverà tutti gli zip
2. **Preserve Structure**: Crea più directory ma evita conflitti di nomi
3. **Overwrite Disabled**: Più sicuro, evita perdita accidentale di dati

Tipicamente:
- 100 file zip (500 MB totali): ~5-10 secondi
- 1000 file zip (5 GB totali): ~1-2 minuti

## Troubleshooting

### Errore: "File ZIP non valido"
- Il file ZIP potrebbe essere corrotto
- Prova con `--verbose` per più dettagli
- Valida il file con: `unzip -t file.zip`

### Errore: "Directory non esiste"
- Controlla che il percorso input sia corretto
- Usa path assoluti: `/home/user/zips` invece di `~/zips`

### File non estratti (permission denied)
- Controlla i permessi della directory di output
- Esegui con permessi sufficienti

## Alternativa: Una-tantum

Se hai solo pochi zip, puoi fare manualmente:
```bash
unzip archive1.zip -d ./output/archive1/
unzip archive2.zip -d ./output/archive2/
```

Ma lo script è più efficiente e robusto per batch grandi.
