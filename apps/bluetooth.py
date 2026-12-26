"""Bluetooth : recherche les appareils BLE à proximité et permet de s'y connecter.V1.1"""
import phone
import appkit
from appkit import W, BLACK, GREY, WHITE, ACCENT, GREEN, RED

try:
    import bluetooth
except ImportError:
    bluetooth = None

PAR_PAGE = 6
_RESULTAT, _FINI = 5, 6          # événements MicroPython du scan
_CONNECTE, _DECONNECTE = 7, 8    # événements de connexion


def nom_annonce(data):
    i = 0
    while i + 1 < len(data) and data[i]:
        if data[i + 1] in (8, 9):            # nom court ou complet
            try:
                return data[i + 2:i + 1 + data[i]].decode()
            except UnicodeError:
                return ""
        i += 1 + data[i]
    return ""


class App(appkit.App):
    title = "Bluetooth"

    def __init__(self):
        self.trouves = {}           # adresse -> [nom, signal, type d'adresse, connectable]
        self.choisi = None          # adresse affichée en détail, ou None pour la liste
        self.lien = None            # None, "attente", "ok" ou "echec"
        self.conn = None
        self.page = 0
        self.scan = False
        self.change = False
        self.message = ""
        self.ble = None
        try:
            self.ble = bluetooth.BLE()
            self.ble.active(False)    # ferme une connexion restée d'une ouverture précédente
            self.ble.active(True)
            self.ble.irq(self.evenement)
            self.chercher()
        except (OSError, AttributeError):
            self.message = "Bluetooth indisponible"

    def evenement(self, ev, data):   # pas de dessin ici : on note seulement
        if ev == _RESULTAT:
            adresse = bytes(data[1])
            ancien = self.trouves.get(adresse, ["", 0, 0, False])
            if adresse in self.trouves or len(self.trouves) < 40:
                self.trouves[adresse] = [nom_annonce(bytes(data[4])) or ancien[0], data[3],
                                         data[0], ancien[3] or data[2] in (0, 1)]
                self.change = True
        elif ev == _FINI:
            self.scan = False
            self.change = True
        elif ev == _CONNECTE:
            self.conn, self.lien, self.change = data[0], "ok", True
        elif ev == _DECONNECTE:
            self.lien = "echec" if self.lien == "attente" else None
            self.conn, self.change = None, True

    def chercher(self):
        self.trouves, self.page, self.scan = {}, 0, True
        self.ble.gap_scan(5000, 30000, 30000, True)
        self.derniere = 0

    def liste(self):
        # les appareils avec un nom d'abord, puis par force du signal
        return sorted(self.trouves.items(), key=lambda a: (not a[1][0], -a[1][1]))

    def pages(self):
        return max(1, (len(self.trouves) + PAR_PAGE - 1) // PAR_PAGE)

    def draw(self):
        appkit.clear()
        texte = self.message or ("Recherche..." if self.scan else
                                 "%d appareil(s)" % len(self.trouves))
        phone.text_c(texte, W // 2, 45, RED if self.message else GREY, phone.SMALL)
        debut = self.page * PAR_PAGE
        if self.choisi is not None:
            self.draw_detail()
            return
        for i, (adresse, (nom, signal, _, _)) in enumerate(self.liste()[debut:debut + PAR_PAGE]):
            y = 60 + i * 36
            phone.round_rect(8, y, W - 16, 32, 6, WHITE)
            phone.text_l(nom[:22] or ":".join("%02X" % b for b in adresse), 16, y + 11,
                         BLACK, phone.SMALL)
            phone.text_l("%d dBm" % signal, 16, y + 24, GREY, phone.TINY)
        appkit.button(20, 282, 130, 30, "Actualiser", ACCENT)
        if self.pages() > 1:
            appkit.button(160, 282, 60, 30, "%d/%d" % (self.page + 1, self.pages()), GREY)

    def draw_detail(self):
        nom, signal, _, connectable = self.trouves[self.choisi]
        phone.fill_rect(0, 32, W, 26, appkit.BG)      # efface le texte du scan
        phone.text_c(nom[:22] or "Sans nom", W // 2, 70, BLACK, phone.BOLD)
        phone.text_c(":".join("%02X" % b for b in self.choisi), W // 2, 100, GREY, phone.SMALL)
        phone.text_c("%d dBm" % signal, W // 2, 122, GREY, phone.SMALL)
        texte, couleur = {
            "attente": ("Connexion...", ACCENT),
            "ok": ("Connecté", GREEN),
            "echec": ("Échec de la connexion", RED),
            None: ("Non connecté" if connectable else "N'accepte pas les connexions", GREY),
        }[self.lien]
        phone.text_c(texte, W // 2, 170, couleur, phone.BOLD)
        if self.lien in ("attente", "ok"):
            appkit.button(20, 220, W - 40, 34, "Annuler" if self.lien == "attente" else "Déconnecter", GREY)
        elif connectable:
            appkit.button(20, 220, W - 40, 34, "Connecter", ACCENT)
        appkit.button(20, 282, 130, 30, "< Liste", ACCENT)

    def couper(self):
        try:
            if self.lien == "attente":
                self.ble.gap_connect(None)            # annule la tentative
            elif self.conn is not None:
                self.ble.gap_disconnect(self.conn)
        except OSError:
            pass
        self.lien = self.conn = None

    def tap_detail(self, x, y):
        if y >= 282 and x < 155:
            self.couper()
            self.choisi = None
        elif 220 <= y < 254:
            if self.lien in ("attente", "ok"):
                self.couper()
            elif self.trouves[self.choisi][3]:
                try:
                    self.lien = "attente"
                    self.ble.gap_connect(self.trouves[self.choisi][2], self.choisi, 5000)
                except OSError:
                    self.lien = "echec"
        else:
            return
        self.draw()

    def on_tick(self, ms):
        if self.change and (not self.scan or ms - self.derniere > 1000):
            self.change, self.derniere = False, ms
            self.draw()

    def on_swipe(self, sens):
        if self.choisi is not None:
            return
        self.page = (self.page + sens) % self.pages()
        self.draw()

    def on_tap(self, x, y):
        if not self.ble:
            return
        if self.choisi is not None:
            self.tap_detail(x, y)
            return
        if 60 <= y < 60 + PAR_PAGE * 36:             # appui sur un appareil
            i = self.page * PAR_PAGE + (y - 60) // 36
            liste = self.liste()
            if i < len(liste):
                self.choisi, self.lien = liste[i][0], None
                if self.scan:
                    self.ble.gap_scan(None)
                    self.scan = False
                self.draw()
            return
        if y < 282:
            return
        if x < 155:
            self.chercher()
            self.draw()
        else:
            self.on_swipe(1)
