import argparse
from pathlib import Path
import numpy as np
from astropy.io import fits


def identify_hot_pixels(fits_path, threshold_sigma=5):
    with fits.open(fits_path) as hdul:
        data = hdul[0].data.astype(float)

        # Calculate stats for the whole image
        mean = np.mean(data)
        std = np.std(data)

        # Define what constitutes a "hot" pixel
        hot_threshold = mean + (threshold_sigma * std)

        # Find pixels above threshold
        hot_pixels = np.where(data > hot_threshold)

        print(f"Total Pixels analyzed: {data.size}")
        print(f"Hot pixels found (> {threshold_sigma}σ): {len(hot_pixels[0])}")

        # Optional: Print first 5 coordinates
        for i in range(min(5, len(hot_pixels[0]))):
            print(
                f"Hot Pixel at: ({hot_pixels[0][i]}, {hot_pixels[1][i]}) Value: {data[hot_pixels[0][i], hot_pixels[1][i]]}")

        return hot_pixels


def main():
    parser = argparse.ArgumentParser(
        description="Identify hot pixels in a single FITS frame."
    )
    parser.add_argument("fits_file", help="Path to the FITS file to analyze.")
    parser.add_argument(
        "--sigma",
        type=float,
        default=5.0,
        help="Threshold sigma for hot pixel detection (default: 5).",
    )

    args = parser.parse_args()
    fits_path = Path(args.fits_file)

    if fits_path.exists():
        identify_hot_pixels(fits_path, threshold_sigma=args.sigma)
    else:
        print(f"Error: File {args.fits_file} not found.")


if __name__ == "__main__":
    main()
