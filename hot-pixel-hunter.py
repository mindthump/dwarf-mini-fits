import numpy as np
from astropy.io import fits
from scipy import ndimage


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


if __name__ == "__main__":
    # Run this on a SINGLE raw frame (not the stack) to see the sensor's health
    identify_hot_pixels("raw_frame_001.fits")