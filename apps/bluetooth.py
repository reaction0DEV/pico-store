"""Bluetooth : recherche les appareils BLE à proximité."""
import phone
import appkit
from appkit import W, BLACK, GREY, WHITE, ACCENT, RED

try:
    import bluetooth
except ImportError:
    bluetooth = None

PAR_PAGE = 6
_RESULTAT, _FINI = 5, 6          # événements MicroPython du scan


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
        self.trouves = {}           # adresse -> [nom, signal]
        self.page = 0
        self.scan = False
        self.change = False
        self.message = ""
        self.ble = None
        try:
            self.ble = bluetooth.BLE()
            self.ble.active(True)
            self.ble.irq(self.evenement)
            self.chercher()
        except (OSError, AttributeError):
            self.message = "Bluetooth indisponible"

    def evenement(self, ev, data):   # pas de dessin ici : on note seulement
        if ev == _RESULTAT:
            adresse = bytes(data[1])
            ancien = self.trouves.get(adresse, ["", 0])
            if adresse in self.trouves or len(self.trouves) < 40:
                self.trouves[adresse] = [nom_annonce(bytes(data[4])) or ancien[0], data[3]]
                self.change = True
        elif ev == _FINI:
            self.scan = False
            self.change = True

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
        for i, (adresse, (nom, signal)) in enumerate(self.liste()[debut:debut + PAR_PAGE]):
            y = 60 + i * 36
            phone.round_rect(8, y, W - 16, 32, 6, WHITE)
            phone.text_l(nom[:22] or ":".join("%02X" % b for b in adresse), 16, y + 11,
                         BLACK, phone.SMALL)
            phone.text_l("%d dBm" % signal, 16, y + 24, GREY, phone.TINY)
        appkit.button(20, 282, 130, 30, "Actualiser", ACCENT)
        if self.pages() > 1:
            appkit.button(160, 282, 60, 30, "%d/%d" % (self.page + 1, self.pages()), GREY)

    def on_tick(self, ms):
        if self.change and (not self.scan or ms - self.derniere > 1000):
            self.change, self.derniere = False, ms
            self.draw()

    def on_swipe(self, sens):
        self.page = (self.page + sens) % self.pages()
        self.draw()

    def on_tap(self, x, y):
        if y < 282 or not self.ble:
            return
        if x < 155:
            self.chercher()
            self.draw()
        else:
            self.on_swipe(1)
