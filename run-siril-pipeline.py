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

    # Use relative paths for Siril commands to bypass parent folder space issues
    # The script assumes it is run from the root of the session folder
    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    # Create directories locally if they don't exist
    for d in [masters_dir, process_dir]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    # 1. Master Dark Logic
    # We check absolute path for Python, but use relative path for Siril
    abs_master_dark = os.path.join(work_dir, masters_dir, "dark_stacked.fits")
    rel_master_dark = "../masters/dark_stacked"  # Siril adds .fits automatically on -out

    if not os.path.exists(abs_master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        # Relative path bypasses the 'DWARF_RAW...' folder name entirely
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f"-out={rel_master_dark}")
        siril.cmd("cd", "..")
    else:
        siril.log("Master Dark found. Skipping.")

    # 2. Master Flat Logic
    abs_master_flat = os.path.join(work_dir, masters_dir, "pp_flat_stacked.fits")
    rel_master_flat = "../masters/pp_flat_stacked"

    if not os.path.exists(abs_master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f"-out={rel_master_flat}")
        siril.cmd("cd", "..")
    else:
        siril.log("Master Flat found. Skipping.")

    # 3. Light Processing
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # Calibration: Using relative paths to the masters
    siril.cmd("preprocess", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")

    siril.cmd("register", "pp_light")

    # Final Stack
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # 4. Post-Stack Enhancement
    siril.cmd("load", "result")
    siril.cmd("background", "-res=20", "-degree=4", "-smoothing=0.5")
    siril.cmd("scnr", "1.0")
    siril.cmd("mirrorx", "-bottomup")

    # 5. StarNet++ Separation
    try:
        siril.log("Initiating StarNet++...")
        siril.cmd("starnet", "-stretch")
    except:
        siril.log("StarNet++ skipped or failed.")

    # 6. Metadata-aware Saving
    try:
        img = siril.get_image()
        raw_time = img.header.get('LIVETIME', img.header.get('EXPTIME', 0))
        lt = int(float(raw_time))
        # Save to parent directory
        siril.cmd("save", f"../result_{lt}s")
    except:
        siril.cmd("save", "../result_final")

    siril.cmd("close")

    # 7. Cleanup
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
        siril.log("Cleanup complete.")


if __name__ == "__main__":
    run_pipeline()