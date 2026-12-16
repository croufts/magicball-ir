"""Planches de vignettes de la bande de texte pour revue visuelle d'une campagne.

Usage : python planches.py <dossier de campagne> [motif=???_*.png] [par_planche=40]
"""
import glob, os, sys
from PIL import Image, ImageDraw

ZONE = (30, 85, 290, 185)            # bande de texte (coordonnées 320x240), un peu élargie
dossier = sys.argv[1]
motif = sys.argv[2] if len(sys.argv) > 2 else "[0-9]*_*.png"
n = int(sys.argv[3]) if len(sys.argv) > 3 else 40
fichiers = [f for f in sorted(glob.glob(os.path.join(dossier, motif))) if "confirm" not in f]
w, h = 2 * (ZONE[2] - ZONE[0]), 2 * (ZONE[3] - ZONE[1])
cols = 4
for p in range(0, len(fichiers), n):
    lot = fichiers[p:p + n]
    rows = (len(lot) + cols - 1) // cols
    P = Image.new("RGB", (cols * w, rows * (h + 14)), "black")
    d = ImageDraw.Draw(P)
    for i, f in enumerate(lot):
        im = Image.open(f).convert("RGB").resize((320, 240)).crop(ZONE).resize((w, h))
        x, y = (i % cols) * w, (i // cols) * (h + 14)
        P.paste(im, (x, y + 14))
        d.text((x + 3, y + 1), os.path.basename(f)[:-4], fill="yellow")
    sortie = os.path.join(dossier, f"planche_{p // n:02d}.png")
    P.save(sortie)
    print(sortie)
