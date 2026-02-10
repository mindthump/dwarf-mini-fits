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

    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    for d in [masters_dir, process_dir]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    # 1. Master Generation (Using Relative Paths)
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

    # 2. Light Processing (Swapped preprocess for calibrate)
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # Using 'calibrate' to ensure compatibility with 1.4.1 engine
    siril.cmd("calibrate", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")

    siril.cmd("register", "pp_light")
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # 3. Post-Stack Enhancement
    siril.cmd("load", "result")
    siril.cmd("background", "-res=20", "-degree=4", "-smoothing=0.5")
    siril.cmd("scnr", "1.0")

    # Photometric Color Calibration (PCC)
    # This requires an internet connection to reach the Nomadic/Gaia catalogs
    # We use 'm42' as a hint for the object if it's in your folder name
    siril.log("Attempting Photometric Color Calibration...")
    try:
        # PCC often needs the focal length and pixel size for the Dwarf Mini
        # Dwarf Mini: Focal Length = 24mm, Pixel Size = 1.45um
        siril.cmd("pcc", "-fl=24", "-ps=1.45", "-o=m42")
    except:
        siril.log("PCC failed. Reverting to Manual Color Calibration.")
        siril.cmd("autostretch")  # Fallback to a basic stretch

    siril.cmd("mirrorx", "-bottomup")

    # 4. StarNet++ and Save
    try:
        siril.cmd("starnet", "-stretch")
    except:
        pass

    save_filename = "result_final"
    try:
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        save_filename = f"result_{lt}s"
        siril.cmd("save", f"../{save_filename}")
    except:
        siril.cmd("save", f"../{save_filename}")

    siril.cmd("close")

    # 5. Final Cleanup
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
        siril.log("Pipeline Finished. Cleanup complete.")


if __name__ == "__main__":
    run_pipeline()