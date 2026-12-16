"""Signaux candidats pour la télécommande MB-1, tirés des sources trouvées en ligne.

usage :
  python candidats.py liste                      -> affiche les candidats
  python candidats.py envoi <nom> [reps]         -> envoie un candidat (reps trames, 100 ms d'écart)
  python candidats.py boucle <nom> [periode_s]   -> renvoie le candidat en boucle (Ctrl+C pour arrêter)
  python candidats.py porteuses <nom> [f1,f2,…]  -> envoie le candidat à plusieurs porteuses imposées (Hz, 0 = module seul)
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocoles as P
from serie import Port


def biphase(demis_pre, demi, bits):
    """demis_pre : durées initiales (porteuse, silence, ...) ; bits : liste 0/1, '1' = porteuse puis silence."""
    niveaux = []
    for b in bits:
        niveaux += [1, 0] if b else [0, 1]
    d = list(demis_pre)
    courant, duree = niveaux[0], 0
    out = []
    for v in niveaux:
        if v == courant:
            duree += demi
        else:
            out.append(duree); courant, duree = v, demi
    if courant == 1:
        out.append(duree)
    if niveaux[0] == 0:            # commence par un silence : on l'ajoute au silence précédent
        d[-1] += out.pop(0)
    return d + out


def bits_msb(v, n):
    return [(v >> i) & 1 for i in range(n - 1, -1, -1)]


def bits_lsb(v, n):
    return [(v >> i) & 1 for i in range(n)]


C = {}
# Source 1 : oscilloscope sur une vraie MB-1 (hacks.esar.org.uk) — trame F1 rejouée telle quelle
for sil in (4333, 4000, 4600, 3800, 5000):
    C[f"esar_F1_s{sil}"] = P.magicball(1, 667, 667, sil)
    C[f"esar_F2_s{sil}"] = P.magicball(2, 667, 667, sil)
# Source 2 : IRMP, famille Grundig/IR60 (pré-bit 528 + 2639, bit 528, départ '1', répétition 117,76 ms)
for code in range(1, 6):
    C[f"grundig_F{code}_msb"] = biphase([528, 2639], 528, [1] + bits_msb(code, 9))
    C[f"grundig_F{code}_lsb"] = biphase([528, 2639], 528, [1] + bits_lsb(code, 9))
    C[f"grundig8_F{code}"] = biphase([528, 2639], 528, [1] + bits_msb(code, 8))
# Source 3 : IRMP, RCII (pré-bit 512 + 2560, bit 512, MSB d'abord, porteuse 31,25 kHz)
for code in range(1, 6):
    C[f"rcii_F{code}"] = biphase([512, 2560], 512, [1] + bits_msb(code, 9))
# Source 4 : Nokia NRC17 (pré 500 + 2500, bit 1 ms, 17 bits LSB d'abord) — mise à l'échelle 4/3 pour coller au demi-bit mesuré
for code in range(1, 6):
    C[f"nrc17_F{code}"] = biphase([500, 2500], 500, [1] + bits_lsb(code, 8) + bits_lsb(0, 4) + bits_lsb(0, 4))
    C[f"nrc17x_F{code}"] = biphase([667, 3333], 667, [1] + bits_lsb(code, 8) + bits_lsb(0, 4) + bits_lsb(0, 4))


def envoyer(port, d, reps):
    port.ecrire(P.ligne_r(d, reps, 100))
    return port.jusqua(delai=5)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "liste"
    if mode == "liste":
        for k, v in C.items():
            print(f"{k:22s} {len(v):3d} durées  {v[:6]}…")
        sys.exit()
    nom = sys.argv[2]
    port = Port()
    if mode == "envoi":
        reps = int(sys.argv[3]) if len(sys.argv) > 3 else 3
        print(envoyer(port, C[nom], reps))
    elif mode == "porteuses":
        # même candidat envoyé à plusieurs porteuses imposées (EN haché par Timer2), 4 s entre chaque
        freqs = [int(f) for f in sys.argv[3].split(",")] if len(sys.argv) > 3 else \
            [24000, 26000, 28000, 30000, 32000, 34000, 36000, 38000, 40000, 0]
        for f in freqs:
            port.ecrire(f"F {f}"); r = port.jusqua(delai=3)
            envoyer(port, C[nom], 3)
            print(f"{time.strftime('%H:%M:%S')} porteuse {r[0] if r else '?'} : {nom} envoyé", flush=True)
            time.sleep(4)
        port.ecrire("F 0"); port.jusqua(delai=3)
    elif mode == "boucle":
        per = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
        n = 0
        try:
            while True:
                envoyer(port, C[nom], 3); n += 1
                print(f"{time.strftime('%H:%M:%S')} envoi {n}", flush=True)
                time.sleep(per)
        except KeyboardInterrupt:
            pass
    port.fermer()
