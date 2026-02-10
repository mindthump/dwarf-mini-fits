import sirilpy as s
import os
from datetime import datetime

# --- CONFIGURATION ---
USE_STARNET = False
FOCAL_LENGTH = "24.0"
PIXEL_SIZE = "1.45"
SENSOR_PROFILE = "Sony IMX662"


def get_utc_timestamp():
    # Matches: date -ju "+%Y%m%dT%H%M%SZ"
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def run_pipeline():
    siril = s.SirilInterface()
    try:
        siril.connect()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    ts = get_utc_timestamp()
    work_dir = os.path.abspath(os.getcwd())
    masters_dir = os.path.join(work_dir, "masters")
    process_dir = os.path.join(work_dir, "process")

    # Ensure directories exist
    for d in [masters_dir, process_dir]:
        os.makedirs(d, exist_ok=True)

    def build_master(source_subdir, name, type_key):
        master_path = os.path.join(masters_dir, f"{name}.fit")
        if os.path.exists(master_path):
            return master_path

        siril.log(f"Building master: {name}")
        siril.cmd("cd", os.path.join(work_dir, source_subdir))
        # Naming the sequence 'tmp' avoids underscores
        siril.cmd("convert", "tmp", "-out=" + process_dir)
        siril.cmd("cd", process_dir)

        norm = "-nonorm" if type_key == "dark" else "-norm=mul"
        siril.cmd("stack", "tmp", "rej", "3", "3", norm, "-out=" + master_path)
        return master_path

    # 1. Idempotent Master Generation
    master_dark = build_master("darks", "dark_stacked", "dark")
    master_flat = build_master("flats", "pp_flat_stacked", "flat")

    # 2. Calibration & Pre-processing
    siril.cmd("cd", os.path.join(work_dir, "lights"))
    # Explicitly name the sequence 'light' (positional argument)
    siril.cmd("convert", "light", "-out=" + process_dir)

    # Move to process and stay there
    siril.cmd("cd", process_dir)

    # 3. Execution Chain
    # Note: calibrate adds 'pp_' to the input name 'light'
    siril.cmd("calibrate", "light", f"-dark={master_dark}", f"-flat={master_flat}", "-cc=dark", "-cfa", "-equalize_cfa",
              "-debayer")

    # Load the resulting sequence
    siril.cmd("load", "pp_light")

    # Register adds 'r_' to 'pp_light'
    siril.cmd("register", "pp_light")

    # Stack the result
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result_stack")

    # 4. Post-Stacking & Correction
    siril.cmd("load", "result_stack")
    siril.cmd("subsky", "4")
    siril.cmd("save", f"{ts}_01_linear_subsky")

    try:
        siril.cmd("platesolve", "-focal", FOCAL_LENGTH, "-pixelsize", PIXEL_SIZE, "-force")
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
        siril.cmd("save", f"{ts}_02_linear_spcc")
    except Exception:
        siril.log("Astrometry failed, applying SCNR fallback.")
        siril.cmd("rmgreen")

    # 5. Non-Linear Processing (Stretching)
    siril.cmd("asinh", "2.0", "0.1")
    siril.cmd("save", f"{ts}_03_stretched")

    if USE_STARNET:
        try:
            siril.cmd("starnet", "-stretch")
            siril.cmd("save", f"{ts}_04_starless")
        except:
            pass

    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")

    # Final save back to root
    final_path = os.path.join(work_dir, f"result_{ts}_final")
    siril.cmd("save", final_path)

    siril.cmd("close")
    siril.log(f"Pipeline complete. Final image: {final_path}.fit")


if __name__ == "__main__":
    run_pipeline()