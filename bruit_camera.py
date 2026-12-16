"""Mesure la variation naturelle de la boule (sans envoi IR) : fraction de pixels bleus par image."""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from balayage_camera import Camera, ZONE
from PIL import Image, ImageStat, ImageChops


def bleus(im):
    z = im.crop(ZONE)
    r, g, b = z.split()
    rg = ImageChops.add(r, g, scale=2.0)                # (R+G)/2
    diff = ImageChops.subtract(b, rg)                   # B - (R+G)/2
    masque = diff.point(lambda v: 255 if v > 45 else 0)
    return ImageStat.Stat(masque).mean[0] / 255 * 100


if __name__ == "__main__":
    duree = float(sys.argv[1]) if len(sys.argv) > 1 else 20
    cam = Camera()
    time.sleep(3)
    t0 = time.time()
    valeurs = []
    while time.time() - t0 < duree:
        time.sleep(0.1)
        im = cam.derniere()
        valeurs.append(bleus(im))
    cam.fermer()
    print(" ".join(f"{v:.1f}" for v in valeurs))
    print(f"min {min(valeurs):.1f}  max {max(valeurs):.1f}  moyenne {sum(valeurs)/len(valeurs):.1f}")
