import os
import csv
from astropy.io import fits
from pathlib import Path


def batch_extract_metadata(directory_path, output_csv="capture_log.csv"):
    path = Path(directory_path)
    fits_files = list(path.glob("*.fit*"))  # Handles .fits and .fit

    if not fits_files:
        print(f"No FITS files found in {directory_path}")
        return

    data_rows = []
    headers_to_save = [
        'DATE-OBS', 'OBJNAME', 'EXPTIME', 'STACKCNT',
        'FOCALLEN', 'INSTRUME', 'RA', 'DEC'
    ]

    for f in fits_files:
        try:
            with fits.open(f) as hdul:
                h = hdul[0].header
                row = {k: h.get(k, "N/A") for k in headers_to_save}
                row['filename'] = f.name
                data_rows.append(row)
        except Exception as e:
            print(f"Error parsing {f.name}: {e}")

    if data_rows:
        with open(output_csv, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['filename'] + headers_to_save)
            writer.writeheader()
            writer.writerows(data_rows)
        print(f"Successfully logged {len(data_rows)} files to {output_csv}")


if __name__ == "__main__":
    # Point this to your Dwarf/Siril output folder
    batch_extract_metadata("./my_astrophoto_folder")