import sirilpy as s
import os
from datetime import datetime, timezone

# --- CONFIGURATION ---
USE_STARNET = False
FOCAL_LENGTH = "24.0"
PIXEL_SIZE = "1.45"
SENSOR_PROFILE = "Sony IMX662"


def get_utc_timestamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def q(path):
    """Explicitly quote paths for Siril's command parser."""
    return f'"{path}"'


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

    # Ensure clean directory state
    os.makedirs(masters_dir, exist_ok=True)
    os.makedirs(process_dir, exist_ok=True)

    def build_master(source_subdir, master_filename, type_key):
        target_path = os.path.join(masters_dir, f"{master_filename}.fit")
        if os.path.exists(target_path):
            siril.log(f"Found existing master: {master_filename}")
            return target_path

        siril.log(f"Building master: {master_filename}")
        # Move to source
        siril.cmd("cd", q(os.path.join(work_dir, source_subdir)))

        # Convert files into the process directory with a fixed name 'tmp_seq'
        siril.cmd("convert", "tmp_seq", "-out=" + q(process_dir))

        # Change to process directory for stacking
        siril.cmd("cd", q(process_dir))

        norm = "-nonorm" if type_key == "dark" else "-norm=mul"
        # In modern Siril, 'convert tmp_seq' creates 'tmp_seq.seq'
        siril.cmd("stack", "tmp_seq", "rej", "3", "3", norm, "-out=" + q(target_path))

        return target_path

    # 1. Master Phase (Idempotent)
    master_dark = build_master("darks", "dark_stacked", "dark")
    master_flat = build_master("flats", "pp_flat_stacked", "flat")

    # 2. Calibration & Registration Phase
    siril.log("Starting Light Calibration...")

    # Move to lights source
    siril.cmd("cd", q(os.path.join(work_dir, "lights")))

    # Convert raw lights to 'light_seq' in the process directory
    siril.cmd("convert", "light_seq", "-out=" + q(process_dir))

    # RELOCATE to process directory and stay there for all batch operations
    siril.cmd("cd", q(process_dir))

    # Calibrate: Input 'light_seq' -> Output prefix 'pp_light'
    siril.cmd("calibrate", "light_seq", f"-dark={q(master_dark)}", f"-flat={q(master_flat)}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")

    # Register: Input 'pp_light' -> Output prefix 'r_pp_light'
    # By using 'load' immediately after 'calibrate', we ensure the sequence is in memory
    siril.cmd("load", "pp_light")
    siril.cmd("register", "pp_light")

    # Stack: Input 'r_pp_light' -> Output 'result_stack.fit'
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result_stack")

    # 3. Post-Processing Phase (One-shot operations on the buffer)
    siril.cmd("load", "result_stack")
    siril.cmd("subsky", "4")
    siril.cmd("save", q(f"{ts}_01_subsky"))

    # Astrometry / SPCC
    try:
        siril.cmd("platesolve", "-focal", FOCAL_LENGTH, "-pixelsize", PIXEL_SIZE, "-force")
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
        siril.cmd("save", q(f"{ts}_02_spcc"))
    except Exception:
        siril.log("Plate solve failed, using SCNR/Green Removal fallback.")
        siril.cmd("rmgreen")

    # Final Stretch and Clean
    siril.cmd("asinh", "2.0", "0.1")
    siril.cmd("save", q(f"{ts}_03_asinh"))

    if USE_STARNET:
        try:
            siril.cmd("starnet", "-stretch")
            siril.cmd("save", q(f"{ts}_04_starless"))
        except:
            pass

    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")

    # Final export to root directory
    final_output = os.path.join(work_dir, f"final_result_{ts}")
    siril.cmd("save", q(final_output))

    siril.cmd("close")
    siril.log(f"Process complete. Output saved to {final_output}.fit")


if __name__ == "__main__":
    run_pipeline()