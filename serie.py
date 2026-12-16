"""Accès au port série sans pyserial : API Win32 (ctypes) sous Windows, termios sous Linux.

Port par défaut : variable d'environnement BOULE_PORT, sinon COM3 (Windows)
ou le premier /dev/ttyACM* ou /dev/ttyUSB* trouvé (Linux).
"""
import glob, os, time

WINDOWS = os.name == "nt"

if WINDOWS:
    import ctypes, msvcrt, subprocess
    from ctypes import wintypes

    class COMMTIMEOUTS(ctypes.Structure):
        _fields_ = [("ReadIntervalTimeout", wintypes.DWORD),
                    ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
                    ("ReadTotalTimeoutConstant", wintypes.DWORD),
                    ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
                    ("WriteTotalTimeoutConstant", wintypes.DWORD)]
else:
    import fcntl, termios


def port_par_defaut():
    if os.environ.get("BOULE_PORT"):
        return os.environ["BOULE_PORT"]
    if WINDOWS:
        return "COM3"
    ports = sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyUSB*"))
    if not ports:
        raise SystemExit("Aucun Arduino trouvé (/dev/ttyACM* ou /dev/ttyUSB*) : vérifier le câble USB.")
    return ports[0]


class Port:
    def __init__(self, nom=None, baud=115200, attente_reset=2.5):
        nom = nom or port_par_defaut()
        self.tampon = b""
        if WINDOWS:
            subprocess.run(f"mode {nom}: BAUD={baud} PARITY=n DATA=8 STOP=1 dtr=on",
                           shell=True, stdout=subprocess.DEVNULL)
            self.f = open(r"\\.\%s" % nom, "r+b", buffering=0)
            h = msvcrt.get_osfhandle(self.f.fileno())
            to = COMMTIMEOUTS(0xFFFFFFFF, 0, 0, 0, 1000)  # lecture non bloquante
            ctypes.windll.kernel32.SetCommTimeouts(h, ctypes.byref(to))
        else:
            self.fd = os.open(nom, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            vitesse = getattr(termios, "B%d" % baud)
            a = termios.tcgetattr(self.fd)
            a[0] = 0                                             # iflag : brut
            a[1] = 0                                             # oflag : brut
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL | termios.HUPCL
            a[3] = 0                                             # lflag : pas d'écho ni de mode ligne
            a[4] = a[5] = vitesse
            a[6][termios.VMIN] = 0                               # lecture non bloquante
            a[6][termios.VTIME] = 0
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            fl = fcntl.fcntl(self.fd, fcntl.F_GETFL)             # écritures bloquantes, lectures VMIN=0
            fcntl.fcntl(self.fd, fcntl.F_SETFL, fl & ~os.O_NONBLOCK)
        time.sleep(attente_reset)                     # l'ouverture redémarre l'Uno
        self.lire_tout()

    def ecrire(self, ligne):
        d = (ligne + "\n").encode()
        if WINDOWS:
            self.f.write(d)
        else:
            os.write(self.fd, d)
            termios.tcdrain(self.fd)

    def lire_tout(self):
        if WINDOWS:
            d = self.f.read(4096) or b""
        else:
            try:
                d = os.read(self.fd, 4096)
            except BlockingIOError:
                d = b""
        self.tampon += d
        return d

    def ligne(self, delai=5.0):
        fin = time.time() + delai
        while b"\n" not in self.tampon:
            if time.time() > fin:
                return None
            if not self.lire_tout():
                time.sleep(0.002)
        l, self.tampon = self.tampon.split(b"\n", 1)
        return l.decode(errors="replace").strip()

    def jusqua(self, marque="FIN", delai=20.0):
        lignes = []
        fin = time.time() + delai
        while time.time() < fin:
            l = self.ligne(max(0.1, fin - time.time()))
            if l is None:
                break
            if l == marque:
                return lignes
            lignes.append(l)
        return lignes

    def fermer(self):
        if WINDOWS:
            self.f.close()
        else:
            os.close(self.fd)
