"""Sur le PC : python outils/icone.py mon_image.png monappli   ->  icons/monappli.bin
(nécessite Pillow : pip install pillow)"""
import struct
import sys
from PIL import Image

image = Image.open(sys.argv[1]).convert("RGBA").resize((32, 32), Image.LANCZOS)
donnees = bytearray()
for y in range(32):
    for x in range(32):
        r, g, b, a = image.getpixel((x, y))
        c = 0xF81F if a < 128 else (r & 0xF8) << 8 | (g & 0xFC) << 3 | b >> 3
        donnees += struct.pack("<H", c)
with open("icons/%s.bin" % sys.argv[2], "wb") as f:
    f.write(donnees)
