# Boule lumineuse magicball IR — reprogrammer le texte sans télécommande

Boule **magicball IR** (Lumino, 1998) : 16 LED sur un bras tournant affichent un texte défilant,
programmable seulement avec la télécommande infrarouge MB-1. Ici, la télécommande est remplacée par
un **Arduino Uno** et un module IR « capteur d'obstacle », sans ouvrir la boule.
Validé le 14 décembre 2026.

## Utilisation

1. Câblage : module IR GND → GND, + → 5 V, **EN → D3**. Module posé sur le haut du globe, LED vers l'axe.
2. Téléverser `boule_magicball/boule_magicball.ino`.
3. Moniteur série à 115 200 bauds : taper le texte (minuscules, chiffres, espaces), puis Entrée. Compter environ 50 s.

## Protocole retrouvé

- Porteuse vers **28 kHz** (à 38 kHz, la boule ne décode rien), produite par le Timer2 sur la broche EN.
- Trame : porteuse 667 µs, silence 4 333 µs, puis 9 bits biphase (demi-bit 667 µs) : départ « 1 » + code sur 8 bits, poids fort d'abord. Chaque touche est envoyée deux fois, à 100 ms d'écart.
- Mode saisie : F1 (0x01), super-PIN 8196, F5 (0x05). Lettres 0x41–0x5A (affichées en minuscules), chiffres 0x30–0x39, espace 0x20. **Ne jamais envoyer 0x04 (F4)** : avec 3 ou 4 derrière, ce code coupe le récepteur.

## Dossiers

| Dossier ou fichier | Rôle |
| --- | --- |
| `boule_magicball/` | Croquis final |
| `nec_pilote/`, `balayage_nec/`, `ir_uart*/`, `clignote_en/`, `en_permanent/` | Croquis des essais successifs |
| `*.py` | Balayage des protocoles et des codes, détection du clignotement à la caméra, planches de captures |
| `documentation/` | Scans du manuel (gardés en local, non publiés) |
