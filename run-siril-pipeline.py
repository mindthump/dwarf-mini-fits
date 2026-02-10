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

    # Configuration for Dwarf Mini (IMX622)
    FOCAL_LENGTH = "24"
    PIXEL_SIZE = "1.45"

    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    for d in [masters_dir, process_dir]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    # 1. Master Calibration Logic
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

    # 2. Light Processing
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # Calibration & Pre-processing
    siril.cmd("calibrate", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")
    siril.cmd("register", "pp_light")

    # Final Stack (High-aggression outlier rejection)
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # 3. Post-Stack Enhancement (Linear Stage)
    siril.cmd("load", "result")
    siril.cmd("background", "-res=20", "-degree=4", "-smoothing=0.5")
    siril.cmd("scnr", "1.0")

    # 4. Color Science (SPCC)
    siril.log("Plate solving for SPCC...")
    try:
        # Automated plate solve based on FITS headers + Mini specs
        siril.cmd("solve", f"-fl={FOCAL_LENGTH}", f"-ps={PIXEL_SIZE}")
        siril.log("Executing SPCC (Spectrophotometric Color Calibration)...")
        # Using -sensor=cmos for the IMX622
        siril.cmd("spcc", "-sensor=cmos")
    except Exception as e:
        siril.log(f"Plate solve or SPCC failed: {e}")

    # 5. Stretching & Star Removal
    # Apply a light arcsinh stretch to prepare for StarNet while preserving color
    siril.cmd("asinh", "2.0", "0.1")

    try:
        siril.log("Separating Stars via StarNet++...")
        siril.cmd("starnet")
    except:
        siril.log("StarNet++ skipped.")

    # Apply a final Autostretch so the image is viewable
    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")

    # 6. Save and Finalize
    save_filename = "result_final"
    try:
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        save_filename = f"result_{lt}s"
        siril.cmd("save", f"../{save_filename}")
    except:
        siril.cmd("save", f"../{save_filename}")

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
        siril.log("Pipeline Finished. Workspace cleaned.")


if __name__ == "__main__":
    run_pipeline()