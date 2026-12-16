"""Générateurs de trames de télécommande IR sous forme de durées (µs) porteuse allumée / éteinte,
pour la commande « R » du croquis ir_uart2 (le module fournit la porteuse ~38 kHz)."""


def nec(a0, a1, c):
    d = [9000, 4500]
    for b in (a0, a1, c, c ^ 0xFF):
        for i in range(8):
            d += [560, 1690 if (b >> i) & 1 else 560]
    d += [560]
    return d


def magicball(code, demi=667, pre=667, silence=4333):
    """Télécommande MB-1 (relevé sur oscilloscope, hacks.esar.org.uk) : pré-impulsion, silence,
    puis 9 bits biphase (départ + 8 bits, poids fort d'abord) ; '1' = porteuse puis silence."""
    demis = [1, 0]                                     # bit de départ
    for i in range(7, -1, -1):
        demis += [1, 0] if (code >> i) & 1 else [0, 1]
    d = [pre, silence]
    courant, duree = 1, 0                              # on reprend sur la porteuse
    # fusionne les demi-bits de même niveau ; le silence précède le 1er demi-bit (porteuse)
    niveaux = demis
    d_bits, courant, duree = [], niveaux[0], 0
    for v in niveaux:
        if v == courant:
            duree += demi
        else:
            d_bits.append(duree); courant, duree = v, demi
    if courant == 1:
        d_bits.append(duree)
    return d + d_bits


def samsung(a, c):
    """Toshiba TC9012 / Samsung : en-tête 4500/4500, adresse répétée, commande et son complément."""
    d = [4500, 4500]
    for b in (a, a, c, c ^ 0xFF):
        for i in range(8):
            d += [560, 1690 if (b >> i) & 1 else 560]
    d += [560]
    return d


def rc5(adresse, commande, toggle=0):
    """Philips RC5 : 14 bits Manchester, demi-bit 889 µs. '1' = éteint puis allumé."""
    bits = [1, 0 if commande >= 64 else 1, toggle]
    bits += [(adresse >> i) & 1 for i in range(4, -1, -1)]
    bits += [(commande >> i) & 1 for i in range(5, -1, -1)]
    niveaux = []
    for b in bits:
        niveaux += [0, 1] if b else [1, 0]
    # le premier demi-bit (éteint) est implicite : on commence par la première porteuse
    while niveaux and niveaux[0] == 0:
        niveaux.pop(0)
    d, courant, duree = [], niveaux[0], 0
    for v in niveaux:
        if v == courant:
            duree += 889
        else:
            d.append(duree); courant, duree = v, 889
    if courant == 1:
        d.append(duree)
    return d


def sirc12(adresse, commande):
    """Sony SIRC 12 bits : en-tête 2400, bit 1 = 1200, bit 0 = 600, séparateur 600, LSB d'abord."""
    d = [2400, 600]
    for b in [(commande >> i) & 1 for i in range(7)] + [(adresse >> i) & 1 for i in range(5)]:
        d += [1200 if b else 600, 600]
    return d[:-1]


def ligne_r(durees, repetitions=1, pause_ms=40):
    return "R %d %d %s" % (repetitions, pause_ms, " ".join(str(x) for x in durees))


if __name__ == "__main__":
    print(ligne_r(nec(0x00, 0xFF, 0x45)))
    print(ligne_r(rc5(0, 12), 2, 89))
    print(ligne_r(sirc12(1, 21), 3, 25))
