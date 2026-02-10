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

    # Configuration for Dwarf Mini (IMX622 / 662)
    FOCAL_LENGTH = "24.0"
    PIXEL_SIZE = "1.45"
    SENSOR_PROFILE = "Sony IMX662"

    # We store the original starting directory to return to it at the end
    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    for d in [masters_dir, process_dir]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    # --- 1. Master Generation ---
    abs_master_dark = os.path.join(work_dir, masters_dir, "dark_stacked.fits")
    rel_master_dark = "../masters/dark_stacked"
    if not os.path.exists(abs_master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f"-out={rel_master_dark}")
        siril.cmd("cd", "..")

    abs_master_flat = os.path.join(work_dir, masters_dir, "pp_flat_stacked.fits")
    rel_master_flat = "../masters/pp_flat_stacked"
    if not os.path.exists(abs_master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f"-out={rel_master_flat}")
        siril.cmd("cd", "..")

    # --- 2. Light Processing ---
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    siril.cmd("set", "debayer", "on")
    siril.cmd("calibrate", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")
    siril.cmd("register", "pp_light")
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # --- 3. Enhancement ---
    siril.cmd("load", "result")
    siril.cmd("subsky", "4")
    siril.cmd("rmgreen")

    # --- 4. Global Config Solve Strategy ---
    siril.log("Configuring global astrometry settings...")
    siril.cmd("set", "focal", FOCAL_LENGTH)
    siril.cmd("set", "pixelsize", PIXEL_SIZE)
    siril.cmd("mirrorx")

    try:
        siril.cmd("platesolve")
        siril.log(f"Executing SPCC with {SENSOR_PROFILE}...")
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
    except Exception as e:
        siril.log(f"Global config solve failed: {e}")

    # --- 5. Stretching & Finishing ---
    siril.cmd("asinh", "2.0", "0.1")
    try:
        siril.cmd("starnet")
    except:
        pass

    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")

    # --- 6. Save and Directory Reset ---
    try:
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        # Save to the root folder
        siril.cmd("save", f"../result_{lt}s")
    except:
        siril.cmd("save", "../result_final")

    # CRITICAL: Move the Siril CWD back to the root before closing
    # This ensures the GUI doesn't get "stuck" in the /process folder
    siril.cmd("cd", "..")
    siril.log(f"Siril working directory reset to: {work_dir}")

    siril.cmd("close")

    # --- 7. Final Cleanup (Python Side) ---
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
    siril.log("Pipeline Finished.")


if __name__ == "__main__":
    run_pipeline()