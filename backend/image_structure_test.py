import cv2
import numpy as np

path = "storage/uploads/221a98cedf884769b75e44b55f66cc06.png"

image = cv2.imread(path)

if image is None:
    raise RuntimeError("Image could not be opened.")

gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

# Improve visibility of dark regions
clahe = cv2.createCLAHE(
    clipLimit=3.0,
    tileGridSize=(8, 8)
)

enhanced = clahe.apply(gray)

# Detect structural edges
edges = cv2.Canny(enhanced, 40, 120)

def print_ascii(title, source):
    width = 100
    height = int(source.shape[0] * width / source.shape[1] * 0.5)

    resized = cv2.resize(source, (width, height))

    chars = " .:-=+*#%@"

    print(f"\n===== {title} =====\n")

    for row in resized:
        print("".join(
            chars[min(int(pixel) * (len(chars)-1) // 256, len(chars)-1)]
            for pixel in row
        ))

print_ascii("CONTRAST ENHANCED IMAGE", enhanced)
print_ascii("IMAGE EDGE MAP", edges)

print("\n===== IMAGE ANALYSIS =====")
print("Original dimensions:", image.shape[1], "x", image.shape[0])
print("Average brightness:", round(float(np.mean(gray)), 2))
print("Contrast (standard deviation):", round(float(np.std(gray)), 2))
print("Edge pixel percentage:", round(float(np.mean(edges > 0) * 100), 2))
