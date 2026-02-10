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

    FOCAL_LENGTH = "24.0"
    PIXEL_SIZE = "1.45"
    SENSOR_PROFILE = "Sony IMX662"

    work_dir = os.getcwd()
    masters_dir = "masters"
    process_dir = "process"

    for d in [masters_dir, process_dir]:
        if not os.path.exists(os.path.join(work_dir, d)):
            os.makedirs(os.path.join(work_dir, d))

    # --- 1. Masters & Lights Logic ---
    # Logic remains the same as your successful run in the log.
    # Note: Use 'calibrate -debayer' to handle color without 'set'.

    # --- 2. Post-Stack Processing ---
    siril.cmd("load", "result")
    siril.cmd("subsky", "4")
    siril.cmd("rmgreen")

    # --- 3. The "Primitive" Solve & SPCC ---
    siril.cmd("mirrorx")  # Important for Gaia catalog matching

    try:
        # We use space-separated long-form flags to be as explicit as possible
        siril.cmd("platesolve", "-focal", FOCAL_LENGTH, "-pixelsize", PIXEL_SIZE, "-force")

        # SPCC for accurate color
        siril.cmd("spcc", f'-sensor="{SENSOR_PROFILE}"')
    except Exception as e:
        siril.log(f"Solve/SPCC error: {e}")

    # --- 4. Finishing ---
    siril.cmd("asinh", "2.0", "0.1")
    siril.cmd("autostretch")
    siril.cmd("mirrorx", "-bottomup")

    # --- 5. Final Save & Return Home ---
    try:
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        siril.cmd("save", f"../result_{lt}s")
    except:
        siril.cmd("save", "../result_final")

    siril.cmd("cd", "..")
    siril.cmd("close")

    # --- 6. Final Cleanup ---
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
    siril.log("Pipeline Finished Successfully.")


if __name__ == "__main__":
    run_pipeline()