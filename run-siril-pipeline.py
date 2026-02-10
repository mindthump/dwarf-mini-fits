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
    masters_dir = os.path.join(work_dir, "masters")
    process_dir = os.path.join(work_dir, "process")

    for d in [masters_dir, process_dir]:
        if not os.path.exists(d):
            os.makedirs(d)

    # 1. Master Dark Logic
    master_dark = os.path.join(masters_dir, "dark_stacked.fits")
    if not os.path.exists(master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f'-out="{master_dark}"')
        siril.cmd("cd", "..")

    # 2. Master Flat Logic
    master_flat = os.path.join(masters_dir, "pp_flat_stacked.fits")
    if not os.path.exists(master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f'-out="{master_flat}"')
        siril.cmd("cd", "..")

    # 3. Light Processing
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")
    siril.cmd("preprocess", "light", f'-dark="{master_dark}"', f'-flat="{master_flat}"', "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")
    siril.cmd("register", "pp_light")
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # 4. Post-Stack Processing
    siril.cmd("load", "result")

    # Background Extraction: Removes gradients from light pollution
    # -res=20: grid size; -degree=4: polynomial complexity
    siril.log("Executing Background Extraction...")
    siril.cmd("background", "-res=20", "-degree=4", "-smoothing=0.5")

    # Green Noise Reduction (SCNR)
    siril.cmd("scnr", "1.0")

    # Final Orientation
    siril.cmd("mirrorx", "-bottomup")

    # 5. Save Logic
    try:
        img = siril.get_image()
        raw_time = img.header.get('LIVETIME', img.header.get('EXPTIME', 0))
        livetime = int(float(raw_time))
        save_path = os.path.join(work_dir, f"result_{livetime}s.fits")
        siril.cmd("save", f'"{save_path}"')
        siril.log(f"Final processed image saved: result_{livetime}s.fits")
    except Exception as e:
        siril.cmd("save", f'"{os.path.join(work_dir, "result_final.fits")}"')

    siril.cmd("close")

    # 6. Cleanup
    if os.path.exists(process_dir):
        for filename in os.listdir(process_dir):
            file_path = os.path.join(process_dir, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                pass
        siril.log("Intermediate files cleared.")


if __name__ == "__main__":
    run_pipeline()