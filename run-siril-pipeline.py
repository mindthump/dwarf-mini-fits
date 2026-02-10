import os
import time
from datetime import datetime
from sirilpy.wrapper import Wrapper

# --- CONFIGURATION ---
USE_STARNET = False  # Set to True to enable star removal
FOCAL_LENGTH = 24.0
PIXEL_SIZE = 1.45
SENSOR_PROFILE = "Sony IMX662"


def get_utc_timestamp():
    # Matches: date -ju "+%Y%m%dT%H%M%SZ"
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def run_dwarf_pipeline():
    # Initialize the Wrapper API
    # The wrapper handles 'siril-cli' communication and sequence tracking
    siril = Wrapper()

    # Define directories
    work_dir = os.path.abspath(os.getcwd())
    masters_dir = os.path.join(work_dir, "masters")
    process_dir = os.path.join(work_dir, "process")

    for d in [masters_dir, process_dir]:
        os.makedirs(d, exist_ok=True)

    ts = get_utc_timestamp()
    siril.set_working_directory(work_dir)

    # 1. BUILD MASTERS (Idempotent)
    master_dark = os.path.join(masters_dir, "dark_stacked.fit")
    master_flat = os.path.join(masters_dir, "pp_flat_stacked.fit")

    # Dark Master
    if not os.path.exists(master_dark):
        siril.convert("darks", out=process_dir, symbol="dark")
        siril.set_working_directory(process_dir)
        siril.stack("dark", type="rej", sigma_low=3, sigma_high=3, norm="no", out=master_dark)
        siril.set_working_directory(work_dir)

    # Flat Master
    if not os.path.exists(master_flat):
        siril.convert("flats", out=process_dir, symbol="flat")
        siril.set_working_directory(process_dir)
        siril.stack("flat", type="rej", sigma_low=3, sigma_high=3, norm="mul", out=master_flat)
        siril.set_working_directory(work_dir)

    # 2. LIGHT CALIBRATION & PRE-PROCESSING
    siril.set_working_directory(work_dir)
    # Convert raw lights to Siril sequence in process dir
    siril.convert("lights", out=process_dir, symbol="light")

    siril.set_working_directory(process_dir)

    # Calibrate using the masters created/checked above
    # debayer=True is essential for the Dwarf Mini's IMX662 sensor
    siril.preprocess("light", dark=master_dark, flat=master_flat, cfa=True, equalize_cfa=True, debayer=True)

    # 3. REGISTRATION & STACKING
    # The wrapper knows that preprocess created 'pp_light'
    siril.register("pp_light")

    # Integration using Sigma Rejection
    # -out creates a file named 'result_stack.fit'
    siril.stack("r_pp_light", type="rej", sigma_low=4, sigma_high=1.8, norm="mul", out="result_stack")

    # 4. PHOTOMETRIC PROCESSING
    siril.load("result_stack.fit")

    # Background Extraction (Degree 4)
    siril.subsky(4)
    siril.save(f"{ts}_linear_subsky")

    # Plate Solve & SPCC
    try:
        # SPCC requires the specific Dwarf Mini optics data
        siril.platesolve(focal=FOCAL_LENGTH, pixelsize=PIXEL_SIZE, force=True)
        siril.command(f'spcc -sensor="{SENSOR_PROFILE}"')
        siril.save(f"{ts}_linear_spcc")
    except Exception as e:
        print(f"Astrometry failed: {e}. Proceeding with manual color calibration.")
        siril.command("rmgreen")  # Fallback to SCNR

    # 5. POST-LINEAR (THE STRETCH)
    # Preservation of star color via asinh stretch
    siril.command("asinh 2.0 0.1")
    siril.save(f"{ts}_stretched_asinh")

    # Optional StarNet Processing
    if USE_STARNET:
        try:
            # starnet -stretch creates starless.fit and starmask.fit
            siril.command("starnet -stretch")
            siril.save(f"{ts}_starless")
            # You can now process the starless image further...
            # To put stars back later: siril.command("pixelmath 'starless + starmask'")
        except Exception as e:
            print(f"StarNet failed: {e}")

    # Final visual Polish
    siril.command("autostretch")
    siril.command("mirrorx -bottomup")

    final_filename = os.path.join(work_dir, f"result_{ts}_final.fit")
    siril.save(final_filename)

    print(f"Pipeline Complete. Final image saved to: {final_filename}")


if __name__ == "__main__":
    run_dwarf_pipeline()