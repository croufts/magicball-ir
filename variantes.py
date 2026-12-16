"""Envoie des variantes de durées de la trame MB-1 (code donné) en filmant la boule ;
journal des instants d'envoi pour retrouver, sur la vidéo, la variante qui agit."""
import itertools, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocoles as P
from serie import Port

ICI = os.path.dirname(os.path.abspath(__file__))
code = int(sys.argv[1], 0) if len(sys.argv) > 1 else 1
ecart = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
dossier = os.path.join(ICI, "captures", f"variantes_{time.strftime('%H%M')}")
os.makedirs(dossier, exist_ok=True)

variantes = []
for demi in (667, 600, 740, 540, 820):
    for silence in (4333, 3800, 5000, 2700, 6000):
        for pre in (667, 1000):
            variantes.append((demi, silence, pre))
variantes.sort(key=lambda v: (abs(v[0] - 667) + abs(v[1] - 4333) / 4 + abs(v[2] - 667) / 2))

port = Port()
video = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "dshow", "-video_size", "640x480",
                          "-i", "video=Sirius USB2.0 Camera", "-r", "10", "-y", os.path.join(dossier, "video.mp4")],
                         stdin=subprocess.PIPE)
time.sleep(4)
t0 = time.time()
with open(os.path.join(dossier, "journal.txt"), "w", encoding="utf-8") as j:
    for k, (demi, silence, pre) in enumerate(variantes):
        ligne = P.ligne_r(P.magicball(code, demi, pre, silence), 3, 100)
        t = time.time() - t0 + 4
        port.ecrire(ligne); port.jusqua(delai=3)
        msg = f"{t:6.1f} s  variante {k:2d} : demi {demi} silence {silence} pre {pre}"
        print(msg, flush=True); j.write(msg + "\n"); j.flush()
        time.sleep(ecart)
video.communicate(b"q")
port.fermer()
print("FIN", dossier)
