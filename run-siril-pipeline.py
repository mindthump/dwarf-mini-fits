import sirilpy as s
import os

def run_pipeline():
    siril = s.SirilInterface()
    try:
        siril.connect()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    # Use absolute paths to avoid ambiguity with spaces
    work_dir = os.getcwd()
    masters_dir = os.path.join(work_dir, "masters")
    process_dir = os.path.join(work_dir, "process")

    # Create directories
    for d in [masters_dir, process_dir]:
        if not os.path.exists(d):
            os.makedirs(d)

    # 1. Master Dark Logic
    master_dark = os.path.join(masters_dir, "dark_stacked.fits")
    if not os.path.exists(master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        # Added quotes around the output path and explicit stacking type
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f'-out="{master_dark}"')
        siril.cmd("cd", "..")
    else:
        siril.log("Master Dark found. Skipping.")

    # 2. Master Flat Logic
    master_flat = os.path.join(masters_dir, "pp_flat_stacked.fits")
    if not os.path.exists(master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f'-out="{master_flat}"')
        siril.cmd("cd", "..")
    else:
        siril.log("Master Flat found. Skipping.")

    # 3. Light Processing
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # Pass 1: Calibration with quotes around paths
    siril.cmd("preprocess", "light", f'-dark="{master_dark}"', f'-flat="{master_flat}"', "-cc=dark", "-cfa", "-equalize_cfa", "-debayer")

    # Registration
    siril.cmd("register", "pp_light")

    # Pass 2: Final Stack (Speck Killer)
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b", "-out=result")

    # 4. Finalization
    siril.cmd("load", "result")
    siril.cmd("scnr", "1.0")
    siril.cmd("mirrorx", "-bottomup")

    # Try to extract livetime for filename
    try:
        img = siril.get_image()
        # Use a safe get for the header value
        livetime = int(img.header.get('LIVETIME', 0))
        save_path = os.path.join(work_dir, f"result_{livetime}s.fits")
        siril.cmd("save", f'"{save_path}"')
    except:
        siril.cmd("save", "../result_final.fits")

    siril.cmd("close")

if __name__ == "__main__":
    run_pipeline()