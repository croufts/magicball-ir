"""Balayage rapide d'un protocole de télécommande (RC5, SIRC, NEC) avec points de contrôle caméra.

Chaque code est émis par la commande « R » du croquis ir_uart2 ; une image est gardée tous les
--pas codes, puis la recherche se fait à l'œil sur les planches (changement durable de l'affichage).

Usage : python balayage_rapide.py rc5|sirc12|nec --nom dossier [--pas 16] [--debut N] [--adresses a,b]
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serie import Port
from balayage_camera import Camera
import protocoles as P

ICI = os.path.dirname(os.path.abspath(__file__))


def codes(proto, adresses=None):
    if proto == "rc5":
        for a in adresses or range(32):
            for c in range(128):
                yield f"rc5_a{a:02d}_c{c:03d}", P.ligne_r(P.rc5(a, c, 0), 2, 89)
    elif proto == "sirc12":
        for a in adresses or range(32):
            for c in range(128):
                yield f"sirc_a{a:02d}_c{c:03d}", P.ligne_r(P.sirc12(a, c), 3, 25)
    elif proto == "nec":
        for a in adresses or range(256):
            for c in range(256):
                yield f"nec_a{a:02X}_c{c:02X}", P.ligne_r(P.nec(a, a ^ 0xFF, c), 1, 40)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("proto")
    ap.add_argument("--nom", required=True)
    ap.add_argument("--pas", type=int, default=16)
    ap.add_argument("--debut", type=int, default=0)
    ap.add_argument("--fin", type=int, default=10**9)
    ap.add_argument("--adresses", default="")
    a = ap.parse_args()
    adresses = [int(x, 0) for x in a.adresses.split(",")] if a.adresses else None

    dossier = os.path.join(ICI, "captures", a.nom)
    os.makedirs(dossier, exist_ok=True)
    journal = open(os.path.join(dossier, "journal.txt"), "a", encoding="utf-8")
    port = Port()
    cam = Camera()
    time.sleep(4)
    cam.derniere().save(os.path.join(dossier, "000000_reference.png"))
    t0 = time.time()
    for i, (nom, ligne) in enumerate(codes(a.proto, adresses)):
        if i < a.debut:
            continue
        if i > a.fin:
            break
        port.ecrire(ligne)
        port.jusqua(delai=3)
        journal.write(f"{time.time() - t0:.2f}\t{i}\t{nom}\n")
        if i % a.pas == a.pas - 1:
            journal.flush()
            time.sleep(0.4)
            cam.derniere().save(os.path.join(dossier, f"{i:06d}_{nom}.png"))
            print(f"{i:6d} {nom}  ({time.time() - t0:.0f} s)", flush=True)
    print("FINI", flush=True)
    cam.fermer()
    port.fermer()


if __name__ == "__main__":
    main()
