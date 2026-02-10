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

    # Configuration for Dwarf Mini (Sony IMX622 / IMX662 profile)
    FOCAL_LENGTH = "24"
    PIXEL_SIZE = "1.45"
    SENSOR_PROFILE = "Sony IMX662"

    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    # Ensure directories exist
    for d in [masters_dir, process_dir]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    # --- 1. Master Dark Logic ---
    abs_master_dark = os.path.join(work_dir, masters_dir, "dark_stacked.fits")
    rel_master_dark = "../masters/dark_stacked"
    if not os.path.exists(abs_master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f"-out={rel_master_dark}")
        siril.cmd("cd", "..")

    # --- 2. Master Flat Logic ---
    abs_master_flat = os.path.join(work_dir, masters_dir, "pp_flat_stacked.fits")
    rel_master_flat = "../masters/pp_flat_stacked"
    if not os.path.exists(abs_master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f"-out={rel_master_flat}")
        siril.cmd("cd", "..")

    # --- 3. Light Processing ---
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # Calibration using the internal 'calibrate' command
    siril.cmd("calibrate", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")

    siril.cmd("register", "pp_light")

    # Final Stack with high-rejection for Dwarf Mini specks
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # --- 4. Post-Stack Enhancement (Linear) ---
    siril.cmd("load", "result")

    # Background Extraction (Internal name: subsky)
    siril.log("Executing Background Extraction (subsky)...")
    try:
        siril.cmd("subsky", "4")
    except:
        siril.log("Subsky failed.")

    # Green Noise Reduction (Internal name: rmgreen)
    siril.log("Removing Green Noise (rmgreen)...")
    siril.cmd("rmgreen")

    # --- 5. Color Science (Plate Solve & SPCC) ---
    siril.log("Attempting Plate Solve and SPCC...")

    # Dwarf Mini images are often inverted; mirror before solve helps match catalogs
    siril.cmd("mirrorx")

    try:
        # Use short-code syntax confirmed by logs
        siril.cmd("platesolve", f"-fl={FOCAL_LENGTH}", f"-ps={PIXEL_SIZE}", "-force")

        siril.log(f"Executing SPCC with {SENSOR_PROFILE}...")
        # Use quotes for sensor name if it contains spaces
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
    except Exception as e:
        siril.log(f"Solve/SPCC error: {e}. Falling back to Autostretch.")

    # --- 6. Stretching & Star Removal ---
    # Prepare with a light stretch to preserve star color for StarNet
    siril.cmd("asinh", "2.0", "0.1")

    try:
        siril.log("Running StarNet++...")
        siril.cmd("starnet")
    except:
        siril.log("StarNet++ skipped.")

    # Final visual stretch and orientation
    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")

    # --- 7. Save and Finalize ---
    save_filename = "result_final"
    try:
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        save_filename = f"result_{lt}s"
        siril.cmd("save", f"../{save_filename}")
    except:
        siril.cmd("save", f"../{save_filename}")

    siril.cmd("close")

    # --- 8. Cleanup Intermediate Files ---
    abs_process_dir = os.path.join(work_dir, process_dir)
    if os.path.exists(abs_process_dir):
        for filename in os.listdir(abs_process_dir):
            file_path = os.path.join(abs_process_dir, filename)
            try:
                if os.path.isfile(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except:
                pass
        siril.log("Intermediate files cleared. Pipeline complete.")


if __name__ == "__main__":
    run_pipeline()