import os
import argparse
import pandas as pd


def merge_csv_files(input_dir, output_file, threshold=50):
    """Concatenate all CSV files in input_dir and add a threshold column."""
    csv_files = []
    for root, dirs, files in os.walk(input_dir):

        for f in files:
            if f.lower().endswith('.csv'):
                csv_files.append(os.path.join(root, f))
    # csv_files = [f for f in os.listdir(input_dir) if f.lower().endswith('.csv')]

    if len(csv_files) == 0:
        print(f"No CSV files found in {input_dir}")
        return

    dfs = []
    for fn in sorted(csv_files):
        filepath = os.path.join(input_dir, fn)
        df = pd.read_csv(filepath)
        dfs.append(df)
        print(f"Loaded {fn} ({len(df)} rows)")

    merged_df = pd.concat(dfs, ignore_index=True)
    # merged_df['threshold'] = threshold

    merged_df.to_csv(output_file, index=False)
    print(f"Merged {len(csv_files)} files ({len(merged_df)} total rows) -> {output_file}")


if __name__ == '__main__':
    # parser = argparse.ArgumentParser(description='Merge CSV files and add a threshold column.')
    # parser.add_argument('input_dir', help='Directory containing the CSV files to merge')
    # parser.add_argument('-o', '--output', default='merged.csv', help='Output CSV file path (default: merged.csv)')
    # parser.add_argument('-t', '--threshold', type=int, default=50, help='Value for the threshold column (default: 50)')
    # args = parser.parse_args()

    # merge_csv_files(args.input_dir, args.output, args.threshold)
    for yr in range(2017, 2024):
        merge_csv_files(input_dir='X:\\dev\\thermal_time_series\\thermal_sum\\data\\output\\sos_eos\\mce\\MERGE', output_file='X:\\dev\\thermal_time_series\\thermal_sum\\data\\output\\sos_eos\\mce\\crops_sos_mce_all.csv', threshold=50)