import shutil
import re
import argparse
from pathlib import Path

# Verification requires astropy; check availability if --verify is used
try:
    from astropy.io import fits

    ASTROPY_INSTALLED = True
except ImportError:
    ASTROPY_INSTALLED = False


def get_fits_metadata(file_path: Path):
    """Extracts essential metadata for validation."""
    if not ASTROPY_INSTALLED:
        return None
    try:
        with fits.open(file_path) as hdul:
            header = hdul[0].header
            return {
                'exposure': header.get('EXPOSURE') or header.get('EXPTIME'),
                'gain': header.get('GAIN') or header.get('ISO'),
                'x': header.get('NAXIS1'),
                'y': header.get('NAXIS2')
            }
    except Exception as e:
        print(f"Error reading {file_path.name}: {e}")
        return None


def setup_directories(base_path: Path, allowed_names: list[str]):
    """
    Ensures ONLY the allowed directories exist in base_path.
    Wipes any content in allowed dirs, and deletes any unlisted dirs.
    """
    if not base_path.exists():
        base_path.mkdir(parents=True)

    # 1. Clean up or create the allowed directories
    for name in allowed_names:
        target_dir = base_path / name
        if target_dir.exists():
            print(f"Clearing: {target_dir.name}")
            for item in target_dir.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
        else:
            target_dir.mkdir(parents=True)

    # 2. Remove ANY other directories to prevent Siril confusion
    for item in base_path.iterdir():
        if item.is_dir() and item.name not in allowed_names:
            print(f"Removing legacy/foreign directory: {item.name}")
            shutil.rmtree(item)


def get_unique_path(destination: Path) -> Path:
    """Standard stem_n.suffix collision handling."""
    if not destination.exists():
        return destination
    stem, suffix = destination.stem, destination.suffix
    counter = 1
    while True:
        new_path = destination.with_name(f"{stem}_{counter}{suffix}")
        if not new_path.exists():
            return new_path
        counter += 1


def reorganize_fits(root: Path, lights_src_name: str, verify: bool):
    if verify and not ASTROPY_INSTALLED:
        print("Error: 'astropy' is not installed. Cannot perform verification.")
        return

    session_subdir = Path(lights_src_name).name
    dest_root = root / "siril-ready" / session_subdir
    target_dirs = ['lights', 'darks', 'flats', 'biases']
    cali_map = {'dark': 'darks', 'flat': 'flats', 'bias': 'biases'}

    setup_directories(dest_root, target_dirs)

    # 1. Process Lights
    lights_src_path = root / lights_src_name
    lights_dest_path = dest_root / 'lights'
    baseline = None

    if lights_src_path.is_dir():
        for fits_file in lights_src_path.rglob("*.fits"):
            if any(fits_file.name.lower().startswith(s) for s in ["failed", "stacked"]):
                continue

            if verify and baseline is None:
                baseline = get_fits_metadata(fits_file)

            dest = get_unique_path(lights_dest_path / fits_file.name)
            shutil.copy2(fits_file, dest)

    if verify:
        if not baseline:
            print("Error: No valid light frames found to establish verification baseline.")
            return
        print(f"Verification active. Baseline (Lights): {baseline['x']}x{baseline['y']}, Exp: {baseline['exposure']}s")
    else:
        print("Verification disabled. Copying all FITS files found.")

    # 2. Process Calibration Frames (Standard CALI_FRAME)
    cali_root = root / "CALI_FRAME"
    cam_regex = re.compile(r"^cam_0.*$")

    if cali_root.is_dir():
        for src_sub, dest_sub in cali_map.items():
            source_cat = cali_root / src_sub
            dest_cat = dest_root / dest_sub
            if not source_cat.is_dir(): continue

            for folder in source_cat.iterdir():
                if folder.is_dir() and cam_regex.match(folder.name):
                    for fits_file in folder.rglob("*.fits"):
                        if verify:
                            meta = get_fits_metadata(fits_file)
                            if not meta or meta['x'] != baseline['x'] or meta['y'] != baseline['y']:
                                continue
                            if dest_sub == 'darks' and meta['exposure'] != baseline['exposure']:
                                continue

                        dest = get_unique_path(dest_cat / fits_file.name)
                        shutil.copy2(fits_file, dest)

    # 3. Process DWARF_DARK (Additional Dark Source)
    dwarf_dark_path = root / "DWARF_DARK"
    darks_dest_path = dest_root / 'darks'

    if dwarf_dark_path.is_dir():
        print("Processing additional darks from DWARF_DARK...")
        for fits_file in dwarf_dark_path.rglob("*.fits"):
            if verify:
                meta = get_fits_metadata(fits_file)
                if not meta or meta['x'] != baseline['x'] or meta['y'] != baseline['y']:
                    continue
                if meta['exposure'] != baseline['exposure']:
                    continue

            dest = get_unique_path(darks_dest_path / fits_file.name)
            shutil.copy2(fits_file, dest)

    print(f"\nSuccess! Session staged cleanly in: {dest_root}")


def main():
    parser = argparse.ArgumentParser(description="Stage Dwarf telescope FITS files for Siril.")
    parser.add_argument("directory", help="The root session directory.")
    parser.add_argument("lights_dir", help="Subdirectory name containing raw lights.")
    parser.add_argument("--verify", action="store_true", default=False,
                        help="Verify calibration frame metadata against lights (default: False).")

    args = parser.parse_args()
    root = Path(args.directory).resolve()

    if root.is_dir() and (root / args.lights_dir).is_dir():
        reorganize_fits(root, args.lights_dir, args.verify)
    else:
        print("Invalid directory paths provided.")


if __name__ == "__main__":
    main()