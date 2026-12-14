# Create the data files of a project from a CSV (columns: file,dimensione_byte).
# Every file gets random content of the given size, written in blocks:
# even a 1 GB file never sits in memory all at once.
# Usage: python3 make_files.py --csv files.csv --out www
import argparse
import csv
import os

BLOCK = 1024 * 1024                    # write 1 MB at a time

parser = argparse.ArgumentParser(description='Create files with random content from a CSV')
parser.add_argument('--csv', required=True, help='CSV with columns file,dimensione_byte')
parser.add_argument('--out', required=True, help='folder where the files are created')
args = parser.parse_args()

count, total = 0, 0
with open(args.csv, newline='') as f:
    for row in csv.DictReader(f):
        name, size = row['file'], int(row['dimensione_byte'])
        path = os.path.join(args.out, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)   # the name can contain subfolders
        with open(path, 'wb') as out:
            left = size
            while left > 0:
                n = min(BLOCK, left)
                out.write(os.urandom(n))
                left -= n
        count += 1
        total += size

print(f'{count} files, {total} bytes in {args.out}')
