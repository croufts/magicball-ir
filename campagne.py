"""Campagne de recherche du réglage série infrarouge de la MagicBall Lumino.

Hypothèse : l'« appareil infrarouge » de la boule envoie le même protocole que le port RS232
décodé par PyMagicBall (écriture : 02 0D <texte cp437> 03), porté par de l'infrarouge 38 kHz.
Pour chaque réglage (vitesse, format, polarité, cadrage) on écrit un texte très court ;
s'il est accepté, la boule n'affiche presque plus de LED allumées : la fraction de bleu s'effondre.

Usage : python campagne.py [--texte X] [--nom dossier] [--obs 6]
"""
import argparse, itertools, json, os, statistics, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serie import Port
from balayage_camera import Camera

ICI = os.path.dirname(os.path.abspath(__file__))

BAUDS = [4800, 2400, 1200, 9600, 600, 300, 19200]
FORMATS = [("E", 8, 1), ("N", 8, 1), ("O", 8, 1), ("E", 7, 1), ("N", 8, 2), ("O", 7, 1), ("E", 7, 2)]
POLS = [0, 1]


def cadrages(texte):
    t = " ".join(f"{b:02X}" for b in texte.encode("cp437"))
    return {
        "pymagicball": f"02 0D {t} 03",            # cadrage du port RS232
        "sans_cr": f"02 {t} 03",
        "esc": f"1B 02 0D {t} 03",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--texte", default="X")
    ap.add_argument("--nom", default=time.strftime("campagne-%H%M%S"))
    ap.add_argument("--obs", type=float, default=6.0)
    ap.add_argument("--cadrages", default="pymagicball")
    ap.add_argument("--ecart", type=int, default=25)
    ap.add_argument("--arret", action="store_true")
    a = ap.parse_args()

    dossier = os.path.join(ICI, "captures", a.nom)
    os.makedirs(dossier, exist_ok=True)
    journal = open(os.path.join(dossier, "journal.jsonl"), "a", encoding="utf-8")

    port = Port()
    cam = Camera()
    time.sleep(4)

    # référence : 20 s de défilement normal
    t = time.time(); time.sleep(20)
    ref = cam.valeurs(t, time.time())
    ref_moy = statistics.mean(ref)
    seuil = min(0.4 * ref_moy, 0.6 * min(ref))
    cam.derniere().save(os.path.join(dossier, "reference.png"))
    print(f"Référence : bleu moyen {ref_moy:.1f} %, min {min(ref):.1f} ; seuil de succès {seuil:.1f} %", flush=True)

    cadres = cadrages(a.texte)
    essais = [(c, b, f, p) for c in a.cadrages.split(",") for b in BAUDS for f in FORMATS for p in POLS]
    print(f"{len(essais)} essais, ~{len(essais) * (a.obs + 0.7) / 60:.0f} min", flush=True)

    for i, (cad, baud, (par, bits, stop), pol) in enumerate(essais):
        octets = cadres[cad]
        cmd = f"S {baud} {par} {bits} {stop} {pol} {a.ecart} 50 {octets}"
        for _ in range(2):                      # deux envois : robustesse au démarrage de la porteuse
            port.ecrire(cmd)
            rep = port.jusqua()
        t = time.time()
        time.sleep(a.obs)
        vals = cam.valeurs(t + 1.0, time.time())
        moy = statistics.mean(vals) if vals else -1
        nom = f"{i:03d}_{cad}_{baud}{par}{bits}{stop}_p{pol}"
        cam.derniere().save(os.path.join(dossier, nom + ".png"))
        succes = 0 <= moy < seuil
        journal.write(json.dumps({"i": i, "cadrage": cad, "baud": baud, "parite": par, "bits": bits,
                                  "stop": stop, "pol": pol, "bleu_moy": round(moy, 1),
                                  "bleu_min": round(min(vals), 1) if vals else None,
                                  "rx": rep, "succes": succes}) + "\n")
        journal.flush()
        print(f"{nom:32s} bleu {moy:5.1f} %{'   <<< SUCCÈS PROBABLE' if succes else ''}", flush=True)
        if succes and a.arret:
            # confirmation : 10 s supplémentaires, vignettes
            for k in range(5):
                time.sleep(2)
                cam.derniere().save(os.path.join(dossier, f"{nom}_confirm{k}.png"))
            t2 = time.time() - 10
            v2 = cam.valeurs(t2, time.time())
            print(f"CONFIRMATION : bleu moyen sur 10 s = {statistics.mean(v2):.1f} %", flush=True)
            print("REGLAGE_TROUVE " + cmd, flush=True)
            break
    else:
        print("AUCUN_SUCCES", flush=True)
    cam.fermer()
    port.fermer()


if __name__ == "__main__":
    main()
