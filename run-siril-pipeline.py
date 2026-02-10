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

    # Configuration for Dwarf Mini (IMX622 / IMX662 Profile)
    FOCAL_LENGTH = "24.0"
    PIXEL_SIZE = "1.45"
    SENSOR_PROFILE = "Sony IMX662"

    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    # Create directory structure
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

    # Preprocessing with explicit debayering to avoid needing 'set'
    siril.cmd("calibrate", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")
    siril.cmd("register", "pp_light")

    # Stacking (32-bit for high dynamic range)
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # --- 4. Enhancement (Linear State) ---
    siril.cmd("load", "result")

    # Background Extraction (Internal name: subsky)
    siril.log("Executing Background Extraction...")
    try:
        siril.cmd("subsky", "4")
    except:
        siril.log("Subsky failed, skipping...")

    # Green Noise Reduction (Internal name: rmgreen)
    siril.cmd("rmgreen")

    # --- 5. Plate Solve & SPCC ---
    # We mirror first because Dwarf Mini images are often flipped relative to star catalogs
    siril.cmd("mirrorx")

    siril.log("Attempting Plate Solve with primitive tokens...")
    try:
        # Using separate tokens avoids the "Invalid argument -fl=24" error
        siril.cmd("platesolve", "-focal", FOCAL_LENGTH, "-pixelsize", PIXEL_SIZE, "-force")

        siril.log(f"Executing SPCC using profile: {SENSOR_PROFILE}")
        # The sensor string is passed as one argument; Siril parses the name inside
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
    except Exception as e:
        siril.log(f"Astrometry/Color Science failed: {e}")

    # --- 6. Stretching & Star Removal ---
    # Preserve star color with asinh stretch
    siril.cmd("asinh", "2.0", "0.1")

    try:
        siril.log("Attempting StarNet++...")
        siril.cmd("starnet")
    except:
        siril.log("StarNet++ not found or failed; proceeding with stars.")

    # Final visual stretch
    siril.cmd("autostretch")

    # Correct final orientation for viewing (bottom-up)
    siril.cmd("mirrorx", "-bottomup")

    # --- 7. Save and Reset ---
    try:
        # Try to pull exposure time from header for the filename
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        siril.cmd("save", f"../result_{lt}s")
    except:
        siril.cmd("save", "../result_final")

    # Return to root directory so the next run starts clean
    siril.cmd("cd", "..")
    siril.cmd("close")

    # --- 8. Cleanup Intermediate Files ---
    abs_process_dir = os.path.join(work_dir, process_dir)
    if os.path.exists(abs_process_dir):
        siril.log("Cleaning up process directory...")
        for filename in os.listdir(abs_process_dir):
            file_path = os.path.join(abs_process_dir, filename)
            try:
                if os.path.isfile(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except:
                pass

    siril.log("Pipeline processing complete.")


if __name__ == "__main__":
    run_pipeline()