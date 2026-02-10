import sirilpy as s
import os
from datetime import datetime


def run_pipeline():
    siril = s.SirilInterface()
    try:
        siril.connect()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    FOCAL_LENGTH = "24.0"
    PIXEL_SIZE = "1.45"
    SENSOR_PROFILE = "Sony IMX662"
    ts = datetime.now().strftime("%Y%m%d_%H%M")

    work_dir = os.path.abspath(os.getcwd())

    for d in ["masters", "process"]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    def get_master(base_name, source_folder, type_key):
        for ext in ['.fit', '.fits']:
            if os.path.exists(os.path.join(work_dir, "masters", base_name + ext)):
                return f"../masters/{base_name}{ext}"

        siril.log(f"Building {base_name}...")
        siril.cmd("cd", source_folder)
        # Convert type (dark/flat) -> results in dark_.seq / flat_.seq
        siril.cmd("convert", type_key, "-out=../process")
        siril.cmd("cd", "../process")

        norm = "-nonorm" if type_key == "dark" else "-norm=mul"
        rel_out = f"../masters/{base_name}"
        # Use the underscored name for stacking
        siril.cmd("stack", f"{type_key}_", "rej", "3", "3", norm, "-out=" + rel_out)
        siril.cmd("cd", "..")
        return f"../masters/{base_name}.fit"

    # 1. Master Generation
    rel_master_dark = get_master("dark_stacked", "darks", "dark")
    rel_master_flat = get_master("pp_flat_stacked", "flats", "flat")

    # 2. Light Processing
    siril.cmd("cd", "lights")
    # Creates light_.seq in ../process
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # 3. Calibration
    try:
        # Input: light_.seq | Output: pp_light_.seq (due to default naming)
        siril.cmd("calibrate", "light_", "-dark=" + rel_master_dark, "-flat=" + rel_master_flat, "-cc=dark", "-cfa",
                  "-equalize_cfa", "-debayer")
    except Exception as e:
        siril.log(f"Calibration failed: {e}")
        return

    # 4. Registration & Stacking
    try:
        # Refresh Siril's internal sequence list for the new pp_light_
        siril.cmd("seqstat", "pp_light_")
        siril.cmd("load", "pp_light_")

        # Output: r_pp_light_.seq
        siril.cmd("register", "pp_light_")

        # Refresh again for the registered sequence
        siril.cmd("seqstat", "r_pp_light_")
        siril.cmd("stack", "r_pp_light_", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
                  "-out=result_stack")
    except Exception as e:
        siril.log(f"Sequence phase failed: {e}")
        return

    # 5. Post-Stack Processing
    siril.cmd("load", "result_stack")
    siril.cmd("subsky", "4")
    siril.cmd("save", f"{ts}_04_subsky")
    siril.cmd("rmgreen")
    siril.cmd("save", f"{ts}_05_rmgreen")

    # 6. Astrometry
    siril.cmd("mirrorx")
    try:
        siril.cmd("platesolve", "-focal", FOCAL_LENGTH, "-pixelsize", PIXEL_SIZE, "-force")
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
        siril.cmd("save", f"{ts}_06_spcc")
    except Exception as e:
        siril.log(f"Astrometry failed: {e}")

    # 7. Final Stretch
    siril.cmd("asinh", "2.0", "0.1")
    siril.cmd("save", f"{ts}_07_asinh")

    try:
        siril.cmd("starnet")
        siril.cmd("save", f"{ts}_08_starless")
    except:
        pass

    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")
    siril.cmd("save", f"../result_{ts}_final")

    siril.cmd("cd", "..")
    siril.cmd("close")
    siril.log("Processing complete.")


if __name__ == "__main__":
    run_pipeline()