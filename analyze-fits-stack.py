import os
from astropy.io import fits


def analyze_fits_stack(file_path):
    """
    Parses a stacked FITS file to check for capture settings
    and noise reduction metadata.
    """
    if not os.path.exists(file_path):
        print(f"Error: {file_path} not found.")
        return

    with fits.open(file_path) as hdul:
        hdr = hdul[0].header

        # General Specs
        print(f"--- Technical Specs ---")
        print(f"Instrument: {hdr.get('INSTRUME', 'Dwarf Mini')}")
        print(f"Exposures:  {hdr.get('STACKCNT', 'Unknown')} frames")
        print(f"Total Time: {hdr.get('EXPTIME', 'N/A')}s")

        # Plate Solving (WCS)
        if 'CRVAL1' in hdr:
            print(f"\n--- Astrometry ---")
            print(f"Center RA:  {hdr.get('CRVAL1')}")
            print(f"Center Dec: {hdr.get('CRVAL2')}")
        else:
            print("\n[!] Image is not plate-solved.")

        # Noise Stats (Siril specific)
        print(f"\n--- Noise Profile ---")
        print(f"Average Sigma Rejection: {hdr.get('SIGMA', 'N/A')}")
        print(f"Background Noise (RMS):  {hdr.get('NOISE', 'N/A')}")


if __name__ == "__main__":
    # Update this to your exported file from Siril
    analyze_fits_stack("result.fits")