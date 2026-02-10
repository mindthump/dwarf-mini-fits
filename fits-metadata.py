import os
from astropy.io import fits

def extract_astrometry_metadata(file_path):
    """
    Extracts plate-solving (WCS) and capture metadata from a Siril-processed FITS.
    """
    if not os.path.exists(file_path):
        print(f"Error: {file_path} not found.")
        return

    with fits.open(file_path) as hdul:
        header = hdul[0].header

        # Plate-solving data (WCS)
        metadata = {
            "Object": header.get('OBJNAME', 'Unknown'),
            "RA (Center)": header.get('CRVAL1', 'Not Solved'),
            "Dec (Center)": header.get('CRVAL2', 'Not Solved'),
            "Focal Length (mm)": header.get('FOCALLEN', 'N/A'),
            "Pixel Size (um)": header.get('PIXSIZE', 'N/A'),
            "Resolution (arcsec/px)": header.get('RESOLUTION', 'N/A'),
            "Exposure (s)": header.get('EXPTIME', 'N/A'),
            "Total Stack Count": header.get('STACKCNT', 1)
        }

    print(f"--- Metadata for {os.path.basename(file_path)} ---")
    for key, value in metadata.items():
        print(f"{key:25}: {value}")


if __name__ == "__main__":
    # Replace with your actual FITS path
    extract_astrometry_metadata("/Users/ed/Astronomy/Astronomy/DWARF_RAW_TELE_M 42_EXP_15_GAIN_60_2026-01-29-20-34-30-769/stacked-16_M 42_15s60_Duo-Band_20260129-203514474.fits")