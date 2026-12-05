from PIL import Image
import numpy as np

path = "storage/uploads/221a98cedf884769b75e44b55f66cc06.png"

image = Image.open(path).convert("RGBA")
data = np.array(image)

rgb = data[:, :, :3]
alpha = data[:, :, 3]

print("\n===== TRANSPARENCY ANALYSIS =====")

print("Image dimensions:", image.size)
print("Alpha minimum:", int(alpha.min()))
print("Alpha maximum:", int(alpha.max()))
print("Average alpha:", round(float(alpha.mean()), 2))

print("Fully transparent pixels:", int(np.sum(alpha == 0)))
print("Partially transparent pixels:", int(np.sum((alpha > 0) & (alpha < 255))))
print("Fully opaque pixels:", int(np.sum(alpha == 255)))

print("\n===== ALPHA DISTRIBUTION =====")

values, counts = np.unique(alpha, return_counts=True)

for value, count in zip(values[:20], counts[:20]):
    print(f"Alpha {value}: {count} pixels")

print("\n===== IMAGE COMPOSITE TEST =====")

for background_name, background_value in [
    ("WHITE", 255),
    ("BLACK", 0),
]:
    background = np.full_like(rgb, background_value)

    composite = (
        rgb * (alpha[:, :, None] / 255)
        + background * (1 - alpha[:, :, None] / 255)
    ).astype(np.uint8)

    print(f"\n--- {background_name} BACKGROUND ---")

    small = Image.fromarray(composite).convert("L")
    small.thumbnail((80, 30))

    chars = " .:-=+*#%@"

    for row in np.array(small):
        print("".join(
            chars[min(int(v) * 9 // 256, 9)]
            for v in row
        ))

