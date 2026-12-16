"""Chasse au code « figer le texte » de la télécommande MB-1 de la magicball IR.

Principe (manuel magicball IR, 1998) : en mode affichage, F2 fige le texte (mode statique) et F1 passe en
mode saisie (le défilement s'arrête). On envoie des codes à la chaîne et on surveille le MOUVEMENT de
l'affichage (différence entre images successives, indépendante de l'exposition). Quand le texte se fige,
on rejoue les derniers codes un à un : le bon code fait reprendre le défilement (bascule).

Usage : python chasseur.py <famille> [--debut N] [--fin N] [--nom dossier]
familles : rc5, sirc12, sirc15, sirc20, uart, nec, necx (voir generateurs)
"""
import argparse, collections, os, statistics, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageChops, ImageStat
from serie import Port
import protocoles as P

ICI = os.path.dirname(os.path.abspath(__file__))
CAMERA = "Sirius USB2.0 Camera"
W, H = 320, 240
ZONE = (40, 115, 280, 205)


class Mouvement:
    """Caméra 10 i/s : mouvement = |image - précédente| / luminosité, sur la bande de texte."""
    def __init__(self):
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "dshow", "-video_size", "640x480",
               "-i", f"video={CAMERA}", "-vf", f"fps=10,scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        self.serie = collections.deque(maxlen=600)          # (t, mouvement)
        self.derniere = None
        self.v = threading.Lock()
        threading.Thread(target=self._boucle, daemon=True).start()

    def _boucle(self):
        hist = collections.deque(maxlen=40)                    # (t, image grise de la bande de texte)
        while True:
            b = self.p.stdout.read(W * H * 3)
            if len(b) < W * H * 3:
                return
            t = time.time()
            im = Image.frombytes("RGB", (W, H), b)
            g = im.crop(ZONE).convert("L")
            lum = max(1, ImageStat.Stat(g).mean[0])
            ecarts = []
            for lag in (0.3, 0.6, 1.0, 1.5):                   # un défilement périodique ne coïncide pas à tous les décalages
                ref = None
                for (ti, gi) in hist:
                    if ti <= t - lag:
                        ref = gi
                if ref is not None:
                    ecarts.append(ImageStat.Stat(ImageChops.difference(g, ref)).mean[0] / lum * 100)
            hist.append((t, g))
            if len(ecarts) == 4:
                with self.v:
                    self.serie.append((t, max(ecarts)))
                    self.derniere = im

    def mediane(self, duree):
        t = time.time()
        with self.v:
            vals = [m for (ti, m) in self.serie if ti >= t - duree]
        return statistics.median(vals) if len(vals) >= 5 else None

    def image(self):
        with self.v:
            return self.derniere

    def fermer(self):
        self.p.kill()


def generateur(famille):
    if famille == "rc5":
        for a in range(32):
            for c in range(128):
                yield f"rc5 a{a} c{c}", P.ligne_r(P.rc5(a, c, 0), 2, 40)
    elif famille == "sirc12":
        for a in range(32):
            for c in range(128):
                yield f"sirc12 a{a} c{c}", P.ligne_r(P.sirc12(a, c), 3, 25)
    elif famille == "uart":
        for baud in (2400, 1200, 4800, 9600, 600, 300):
            for par, bits, stop in (("N", 8, 1), ("E", 8, 1), ("O", 8, 1), ("E", 7, 1), ("O", 7, 1), ("N", 7, 2), ("N", 8, 2)):
                for pol in (0, 1):
                    for b in range(256):
                        yield f"uart {baud}{par}{bits}{stop} p{pol} 0x{b:02X}", f"S {baud} {par} {bits} {stop} {pol} 0 15 {b:02X}"
    elif famille == "uart1":                              # une touche = un octet, formats les plus courants
        for baud in (2400, 1200, 4800, 9600, 600, 300):
            for par in ("N", "E"):
                for pol in (0, 1):
                    for b in range(256):
                        yield f"uart {baud}{par}81 p{pol} 0x{b:02X}", f"S {baud} {par} 8 1 {pol} 0 15 {b:02X} {b:02X}"
    elif famille == "nec":
        for a in range(256):
            for c in range(256):
                yield f"nec a{a:02X} c{c:02X}", P.ligne_r(P.nec(a, a ^ 0xFF, c), 1, 30)
    elif famille == "nec64":                              # 50 touches : codes de commande bas
        for a in range(256):
            for c in range(64):
                yield f"nec64 a{a:02X} c{c:02X}", P.ligne_r(P.nec(a, a ^ 0xFF, c), 1, 25)
    elif famille == "samsung64":
        for a in range(256):
            for c in range(64):
                yield f"samsung a{a:02X} c{c:02X}", P.ligne_r(P.samsung(a, c), 1, 25)
    elif famille == "necx":
        for a1 in range(256):
            for c in range(256):
                yield f"necx a00{a1:02X} c{c:02X}", P.ligne_r(P.nec(0x00, a1, c), 1, 30)
    else:
        raise SystemExit("famille inconnue")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("famille")
    ap.add_argument("--debut", type=int, default=0)
    ap.add_argument("--fin", type=int, default=10**9)
    ap.add_argument("--nom", default=None)
    ap.add_argument("--fenetre", type=float, default=1.5)
    ap.add_argument("--ratio", type=float, default=0.55)
    a = ap.parse_args()
    dossier = os.path.join(ICI, "captures", a.nom or f"chasse_{a.famille}_{time.strftime('%H%M')}")
    os.makedirs(dossier, exist_ok=True)
    jr = open(os.path.join(dossier, "journal.txt"), "a", encoding="utf-8")

    def log(msg):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True); jr.write(line + "\n"); jr.flush()

    port = Port()
    cam = Mouvement()
    time.sleep(9)
    # référence : 15 s de défilement
    vals = []
    t0 = time.time()
    while time.time() - t0 < 15:
        time.sleep(0.5)
        m = cam.mediane(a.fenetre)
        if m is not None:
            vals.append(m)
    vals.sort()
    creux, med = vals[len(vals) // 10], statistics.median(vals)
    seuil = a.ratio * med
    cam.image().save(os.path.join(dossier, "reference.png"))
    log(f"référence mouvement : médiane {med:.1f}, creux {creux:.1f} -> seuil figé {seuil:.1f}")

    trace = open(os.path.join(dossier, "trace.csv"), "a", encoding="utf-8")
    envoyes = collections.deque(maxlen=80)               # (t, i, nom, ligne)
    i = -1
    for i, (nom, ligne) in enumerate(generateur(a.famille)):
        if i < a.debut:
            continue
        if i > a.fin:
            break
        port.ecrire(ligne)
        port.jusqua(delai=3)
        envoyes.append((time.time(), i, nom, ligne))
        trace.write(f"{time.time():.2f};{i};{nom};{cam.mediane(0.4) or 0:.2f}\n")
        if i % 200 == 0:
            log(f"{i} {nom} mouvement {cam.mediane(a.fenetre) or 0:.1f}")
        m = cam.mediane(a.fenetre)
        if m is not None and m < seuil:
            tdet = time.time()
            log(f"*** AFFICHAGE FIGÉ (mouvement {m:.1f} < {seuil:.1f}) après {nom}")
            cam.image().save(os.path.join(dossier, f"fige_{i}.png"))
            # candidats : codes envoyés dans les 4 dernières secondes, du plus ancien au plus récent
            cands = [e for e in envoyes if e[0] >= tdet - a.fenetre - 2.5]
            log("candidats : " + ", ".join(e[2] for e in cands))
            # 1) le gel persiste-t-il sans rien envoyer ? (sinon : lumière, caméra, passage « ffff »)
            time.sleep(3.0)
            m1 = cam.mediane(a.fenetre)
            if m1 is None or m1 > seuil:
                log(f"  fausse alerte : le mouvement revient seul ({m1 or 0:.1f})")
                continue
            trouve = None
            for (_, j, nomc, lignec) in cands:
                port.ecrire(lignec); port.jusqua(delai=3)
                time.sleep(a.fenetre + 0.8)
                m2 = cam.mediane(a.fenetre)
                log(f"  rejoue {nomc} -> mouvement {m2 or 0:.1f}")
                if m2 is not None and m2 > 1.6 * seuil:
                    cam.image().save(os.path.join(dossier, f"repart_{j}.png"))
                    # 2) bascule reproductible : le même code doit refiger puis relancer
                    ok = []
                    for k in range(4):
                        port.ecrire(lignec); port.jusqua(delai=3)
                        time.sleep(a.fenetre + 0.8)
                        mk = cam.mediane(a.fenetre) or 0
                        cam.image().save(os.path.join(dossier, f"bascule_{j}_{k}.png"))
                        ok.append(mk < seuil if k % 2 == 0 else mk > 1.6 * seuil)
                        log(f"  bascule {k}: mouvement {mk:.1f} -> {'ok' if ok[-1] else 'non'}")
                    if sum(ok) >= 3:
                        trouve = (nomc, lignec)
                        break
            if trouve:
                log(f"TROUVE {trouve[0]}  (ligne : {trouve[1]})")
                break
            log("aucun candidat ne relance le défilement ; reprise du balayage")
            # attendre que le défilement reprenne seul (effet naturel) avant de continuer
            for _ in range(20):
                time.sleep(0.5)
                if (cam.mediane(a.fenetre) or 0) > 2 * seuil:
                    break
    log(f"FIN (dernier indice {i})")
    cam.fermer(); port.fermer()


if __name__ == "__main__":
    main()
