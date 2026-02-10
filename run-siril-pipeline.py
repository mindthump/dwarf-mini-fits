import sirilpy as s
import os
import shutil

def run_pipeline():
    siril = s.SirilInterface()
    try:
        siril.connect()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    # Use absolute paths to mitigate issues with spaces in directory names
    work_dir = os.getcwd()
    masters_dir = os.path.join(work_dir, "masters")
    process_dir = os.path.join(work_dir, "process")

    # Create directories if they do not exist
    for d in [masters_dir, process_dir]:
        if not os.path.exists(d):
            os.makedirs(d)

    # 1. Master Dark Logic
    master_dark = os.path.join(masters_dir, "dark_stacked.fits")
    if not os.path.exists(master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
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

    # Pass 1: Calibration (Darks, Flats, and Cosmetic Correction)
    siril.cmd("preprocess", "light", f'-dark="{master_dark}"', f'-flat="{master_flat}"', "-cc=dark", "-cfa", "-equalize_cfa", "-debayer")

    # Registration (Aligning the stars)
    siril.cmd("register", "pp_light")

    # Pass 2: Final Stack (High-aggression rejection to kill specks)
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b", "-out=result")

    # 4. Finalization and Save
    siril.cmd("load", "result")
    siril.cmd("scnr", "1.0")
    siril.cmd("mirrorx", "-bottomup")

    try:
        img = siril.get_image()
        # Header keys are case-sensitive in the API; Dwarf usually uses LIVETIME
        raw_time = img.header.get('LIVETIME', img.header.get('EXPTIME', 0))
        livetime = int(float(raw_time))
        save_path = os.path.join(work_dir, f"result_{livetime}s.fits")
        siril.cmd("save", f'"{save_path}"')
        siril.log(f"Process complete. Saved as: result_{livetime}s.fits")
    except Exception as e:
        siril.cmd("save", f'"{os.path.join(work_dir, "result_final.fits")}"')
        siril.log(f"Metadata save failed, saved as result_final.fits: {e}")

    siril.cmd("close")

    # 5. Post-Process Cleanup
    # Deletes intermediate files in the process folder to save disk space
    if os.path.exists(process_dir):
        siril.log("Starting cleanup of intermediate process files...")
        for filename in os.listdir(process_dir):
            file_path = os.path.join(process_dir, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                siril.log(f"Failed to delete {file_path}. Reason: {e}")
        siril.log("Cleanup complete.")

if __name__ == "__main__":
    run_pipeline()