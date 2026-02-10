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

    # Constants for Dwarf Mini
    FOCAL_LENGTH = "24.0"
    PIXEL_SIZE = "1.45"
    SENSOR_PROFILE = "Sony IMX662"

    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    # --- 1. Master Generation & Light Preprocessing ---
    # (Abbreviated: Keep your existing logic for darks/flats conversion and stacking)

    # --- 2. Light Processing ---
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")

    # REMOVED: siril.cmd("set", "preprocessing.debayer=on")
    # The flag -debayer in the command below is sufficient.
    siril.cmd("calibrate", "light", "-dark=../masters/dark_stacked", "-flat=../masters/pp_flat_stacked", "-cc=dark",
              "-cfa", "-equalize_cfa", "-debayer")
    siril.cmd("register", "pp_light")
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # --- 3. Astrometry & Enhancement ---
    siril.cmd("load", "result")
    siril.cmd("subsky", "4")
    siril.cmd("rmgreen")

    # By passing -fl and -ps directly, we ignore the broken 'set' command
    try:
        siril.log("Attempting Plate Solve with direct parameters...")
        siril.cmd("platesolve", "-fl", FOCAL_LENGTH, "-ps", PIXEL_SIZE, "-force")
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
    except Exception as e:
        siril.log(f"Platesolve/SPCC skipped: {e}")

    # --- 4. Finishing & Cleanup ---
    siril.cmd("asinh", "2.0", "0.1")
    siril.cmd("autostretch")

    # Save to root and reset CWD
    siril.cmd("save", "../result_final")
    siril.cmd("cd", "..")
    siril.cmd("close")

    # Final directory cleanup
    # (Keep your existing shutil logic here)
    siril.log("Pipeline Finished.")


if __name__ == "__main__":
    run_pipeline()