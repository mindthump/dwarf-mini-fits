import sirilpy as s
import os
import shutil
import re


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

    # 1. Master Dark Logic
    abs_master_dark = os.path.join(work_dir, masters_dir, "dark_stacked.fits")
    rel_master_dark = "../masters/dark_stacked"

    if not os.path.exists(abs_master_dark):
        siril.cmd("cd", "darks")
        siril.cmd("convert", "dark", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "dark", "rej", "3", "3", "-nonorm", f"-out={rel_master_dark}")
        siril.cmd("cd", "..")

    # 2. Master Flat Logic
    abs_master_flat = os.path.join(work_dir, masters_dir, "pp_flat_stacked.fits")
    rel_master_flat = "../masters/pp_flat_stacked"

    if not os.path.exists(abs_master_flat):
        siril.cmd("cd", "flats")
        siril.cmd("convert", "flat", "-out=../process")
        siril.cmd("cd", "../process")
        siril.cmd("stack", "flat", "rej", "3", "3", "-norm=mul", f"-out={rel_master_flat}")
        siril.cmd("cd", "..")

    # 3. Light Processing
    siril.cmd("cd", "lights")
    siril.cmd("convert", "light", "-out=../process")
    siril.cmd("cd", "../process")
    siril.cmd("preprocess", "light", f"-dark={rel_master_dark}", f"-flat={rel_master_flat}", "-cc=dark", "-cfa",
              "-equalize_cfa", "-debayer")
    siril.cmd("register", "pp_light")

    # 4. Final Stack & Rejection Logging
    siril.log("Starting Final Stack with Rejection...")
    siril.cmd("stack", "r_pp_light", "rej", "4", "1.8", "-norm=mul", "-output_norm", "-rgb_equal", "-32b",
              "-out=result")

    # Logic to capture rejection stats (if available in current sirilpy session log)
    rejection_summary = "Rejection stats not captured."
    # In 1.4.1, we use siril.get_image() to see if metadata contains stacking stats
    try:
        res_img = siril.get_image()
        # Some stacking stats are stored in the FITS history/comments
        rejection_summary = f"Stacked {res_img.header.get('NCOMBINE', 'unknown')} frames."
    except:
        pass

    # 5. Post-Stack Enhancement
    siril.cmd("load", "result")
    siril.cmd("background", "-res=20", "-degree=4", "-smoothing=0.5")
    siril.cmd("scnr", "1.0")
    siril.cmd("mirrorx", "-bottomup")

    # 6. StarNet++
    try:
        siril.cmd("starnet", "-stretch")
    except:
        siril.log("StarNet++ skipped.")

    # 7. Final Save
    save_filename = "result_final"
    try:
        img = siril.get_image()
        lt = int(float(img.header.get('LIVETIME', img.header.get('EXPTIME', 0))))
        save_filename = f"result_{lt}s"
        siril.cmd("save", f"../{save_filename}")
    except:
        siril.cmd("save", f"../{save_filename}")

    siril.cmd("close")

    # 8. Report Generation
    report_path = os.path.join(work_dir, "stack_report.txt")
    with open(report_path, "w") as f:
        f.write(f"Session: {os.path.basename(work_dir)}\n")
        f.write(f"Final File: {save_filename}.fits\n")
        f.write(f"Info: {rejection_summary}\n")
        f.write("-" * 30 + "\n")
        f.write("Stacking Parameters: Sigma Rejection 4.0 / 1.8\n")
        f.write("Calibration: Darks, Flats, and Cosmetic Correction applied.\n")

    # 9. Cleanup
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
        siril.log("Cleanup complete. Report generated.")


if __name__ == "__main__":
    run_pipeline()