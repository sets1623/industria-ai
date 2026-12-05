from PIL import Image

image_path = "storage/uploads/221a98cedf884769b75e44b55f66cc06.png"

image = Image.open(image_path).convert("L")

width = 100
height = int(image.height * width / image.width * 0.5)

image = image.resize((width, height))

characters = "  ..:-=+*#%@"

print("\n===== IMAGE PREVIEW (TEXT MODE) =====\n")

for y in range(height):
    line = ""

    for x in range(width):
        brightness = image.getpixel((x, y))
        index = int(brightness / 255 * (len(characters) - 1))
        line += characters[index]

    print(line)

print("\n===== PREVIEW COMPLETE =====")
