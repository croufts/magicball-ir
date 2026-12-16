"""Balayage des codes NEC de la boule lumineuse avec observation par caméra.

Le texte de la boule défile en permanence : la fraction de pixels bleus varie
naturellement de ~17 à ~73 %. Le signal recherché est donc l'extinction
(fraction de bleu quasi nulle pendant plus d'une seconde), typique d'une touche
marche/arrêt. Si la boule s'éteint, le même code est renvoyé pour la rallumer.

Pour chaque code : vignette + mesures dans captures/<nom>/resultats.csv.
Usage : python balayage_camera.py [--adresses 00FF,00EF,007F] [--debut 0] [--fin 255] [--attente 1.5]
"""
import argparse, csv, os, subprocess, threading, time
from PIL import Image, ImageChops, ImageStat

PORT = r"\\.\COM3"
CAMERA = "Sirius USB2.0 Camera"
W, H = 320, 240
ZONE = (50, 80, 275, 140)          # zone du texte sur la boule (coordonnées 320x240)
SEUIL_ETEINT = 6.0                 # % de pixels bleus en dessous duquel la boule est considérée éteinte
ICI = os.path.dirname(os.path.abspath(__file__))


class Camera:
    def __init__(self):
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "dshow",
               "-video_size", "640x480", "-i", f"video={CAMERA}",
               "-vf", f"fps=10,scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        self.images = []                # (instant, image PIL, fraction de bleu)
        self.verrou = threading.Lock()
        threading.Thread(target=self._lire, daemon=True).start()

    def _lire(self):
        taille = W * H * 3
        while True:
            b = self.p.stdout.read(taille)
            if len(b) < taille:
                return
            im = Image.frombytes("RGB", (W, H), b)
            v = bleus(im)
            with self.verrou:
                self.images.append((time.time(), im, v))
                self.images = self.images[-300:]

    def valeurs(self, t0, t1):
        with self.verrou:
            return [v for t, im, v in self.images if t0 <= t <= t1]

    def derniere(self):
        with self.verrou:
            return self.images[-1][1] if self.images else None

    def fermer(self):
        self.p.kill()


def bleus(im):
    """Pourcentage de pixels nettement bleus (LED) dans la zone du texte."""
    z = im.crop(ZONE)
    r, g, b = z.split()
    diff = ImageChops.subtract(b, ImageChops.add(r, g, scale=2.0))   # B - (R+G)/2
    return ImageStat.Stat(diff.point(lambda v: 255 if v > 15 else 0)).mean[0] / 255 * 100


def stats(vals):
    if not vals:
        return 0.0, 0.0, 0.0
    eteint = sum(v < SEUIL_ETEINT for v in vals) / len(vals)
    return sum(vals) / len(vals), min(vals), eteint


class Uno:
    def __init__(self):
        subprocess.run("mode COM3: BAUD=115200 PARITY=n DATA=8 STOP=1",
                       shell=True, stdout=subprocess.DEVNULL)
        self.port = open(PORT, "wb", buffering=0)
        time.sleep(2.5)                  # l'ouverture du port redémarre l'Uno

    def envoyer(self, a0, a1, c):
        self.port.write(f"{a0} {a1} {c:02X}\n".encode())

    def fermer(self):
        self.port.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adresses", default="00FF,00EF,007F")
    ap.add_argument("--debut", type=lambda s: int(s, 0), default=0)
    ap.add_argument("--fin", type=lambda s: int(s, 0), default=255)
    ap.add_argument("--attente", type=float, default=1.5)
    ap.add_argument("--nom", default=time.strftime("%Y%m%d-%H%M%S"))
    a = ap.parse_args()

    dossier = os.path.join(ICI, "captures", a.nom)
    os.makedirs(dossier, exist_ok=True)
    uno = Uno()
    cam = Camera()
    time.sleep(3)
    cam.derniere().save(os.path.join(dossier, "reference.png"))

    f = open(os.path.join(dossier, "resultats.csv"), "w", newline="", encoding="utf-8")
    ecr = csv.writer(f, delimiter=";")
    ecr.writerow(["adresse", "commande", "bleu_moy_avant", "bleu_moy_apres",
                  "bleu_min_apres", "part_eteinte_apres", "evenement"])
    trouves = []
    try:
        for adr in a.adresses.split(","):
            a0, a1 = adr[:2], adr[2:]
            for c in range(a.debut, a.fin + 1):
                t = time.time()
                moy_av, _, _ = stats(cam.valeurs(t - 1.0, t))
                uno.envoyer(a0, a1, c)
                time.sleep(a.attente)
                t2 = time.time()
                moy_ap, min_ap, et = stats(cam.valeurs(t + 0.3, t2))
                nom = f"{a1}{a0}_{c:02X}"
                cam.derniere().save(os.path.join(dossier, nom + ".png"))
                evt = ""
                if et >= 0.6:
                    evt = "ETEINTE"
                    trouves.append(nom)
                    print(f"*** 0x{a1}{a0} cmd 0x{c:02X} : la boule semble ÉTEINTE, renvoi pour rallumer", flush=True)
                    time.sleep(1.0)
                    uno.envoyer(a0, a1, c)
                    time.sleep(2.5)
                    t3 = time.time()
                    moy_r, _, et_r = stats(cam.valeurs(t3 - 1.0, t3))
                    cam.derniere().save(os.path.join(dossier, nom + "_rallumage.png"))
                    evt += " puis RALLUMEE" if et_r < 0.3 else " RESTEE ETEINTE"
                    print(f"    -> {evt} (bleu {moy_r:.1f} %)", flush=True)
                ecr.writerow([a1 + a0, f"{c:02X}", f"{moy_av:.1f}", f"{moy_ap:.1f}",
                              f"{min_ap:.1f}", f"{et:.2f}", evt])
                f.flush()
                print(f"0x{a1}{a0} cmd 0x{c:02X}  bleu {moy_av:5.1f} -> {moy_ap:5.1f}  (min {min_ap:5.1f})", flush=True)
    finally:
        f.close()
        cam.fermer()
        uno.fermer()
    print("CODES AYANT ÉTEINT LA BOULE :", ", ".join(trouves) or "aucun", flush=True)


if __name__ == "__main__":
    main()
