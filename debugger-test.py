import sirilpy as s
siril = s.SirilInterface()
if siril.connect():
    print("Connected successfully!")
else:
    print("Connection failed")

def siril_module_example():
    try:
        filename = siril.get_image_filename()
        siril.log(f"Opened file: {filename}")

    except AttributeError as e:
        siril.log(f"Error: {e}")

# Run the function
if __name__ == "__main__":
    siril_module_example()