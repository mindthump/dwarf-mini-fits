import sirilpy as s
import os

def run_pipeline():
    siril = s.SirilInterface()
    try:
        siril.connect()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    # 1. Setup Environment
    # Siril 1.4.1 allows getting/setting the working directory
    # Ensure your paths are absolute or correctly relative to the launch point
    work_dir = os.getcwd()
    masters_dir = os.path.join(work_dir, "masters")
    process_dir = os.path.join(work_dir, "process")

    # Create directories if they don't exist
    for d in [masters_dir, process_dir]:
        if not os.path.exists(d):
            os.makedirs(d)

    # 2. Master Dark Logic
    master_dark = os.path.join(masters_dir, "dark_stacked.fits")
    if not os.path.exists(master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f"-out={master_dark}")
        siril.cmd("cd", "..")
    else:
        siril.log("Master Dark found. Skipping stacking.")

    # 3. Master Flat Logic
    master_flat = os.path.join(masters_dir, "pp_flat_stacked.fits")
    if not os.path.exists(master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f"-out={master_flat}")
        siril.cmd("cd", "..")
    else:
        siril.log("Master Flat found. Skipping stacking.")

    # 4. Light Processing
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # Calibration with Cosmetic Correction
    siril.cmd("preprocess", "light", f"-dark={master_dark}", f"-flat={master_flat}", "-cc=dark", "-cfa", "-equalize_cfa", "-debayer")

    # Registration
    siril.cmd("register", "pp_light")

    # Stacking with "Speck Killer" rejection
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b", "-out=result")

    # 5. Finalization
    siril.cmd("load", "result")
    siril.cmd("scnr", "1.0")
    siril.cmd("mirrorx", "-bottomup")

    # 6. Metadata-aware Saving
    # Python allows us to inspect the image object directly
    try:
        img = siril.get_image()
        livetime = img.header.get('LIVETIME', 'unknown')
        save_name = f"../result_{livetime}s.fits"
        siril.cmd("save", save_name)
        siril.log(f"Final image saved as {save_name}")
    except Exception as e:
        siril.cmd("save", "../result_final.fits")
        siril.log(f"Metadata save failed, saved as default: {e}")

    siril.cmd("close")

if __name__ == "__main__":
    run_pipeline()