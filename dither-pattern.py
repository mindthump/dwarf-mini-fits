import matplotlib.pyplot as plt
import re


def plot_dither_offsets(seq_file_path):
    offsets_x = []
    offsets_y = []

    # Siril .seq files contain shifts in the image metadata lines
    with open(seq_file_path, 'r') as f:
        for line in f:
            # Match shifts: dX and dY are usually recorded during registration
            match = re.search(r'shift=([\d\.-]+)\s+([\d\.-]+)', line)
            if match:
                offsets_x.append(float(match.group(1)))
                offsets_y.append(float(match.group(2)))

    if not offsets_x:
        print("No shift data found. Ensure the sequence has been registered.")
        return

    plt.figure(figsize=(8, 8))
    plt.scatter(offsets_x, offsets_y, c=range(len(offsets_x)), cmap='viridis')
    plt.colorbar(label='Frame Index')
    plt.title('Dwarf Mini Automatic Dithering Pattern')
    plt.xlabel('X Offset (pixels)')
    plt.ylabel('Y Offset (pixels)')
    plt.grid(True)
    plt.show()

# plot_dither_offsets("process/light.seq")