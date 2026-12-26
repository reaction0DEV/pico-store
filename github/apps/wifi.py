"""Wi-Fi : recherche les réseaux, se connecte et mémorise les mots de passe (wifi.json)."""
import json
import time
import network
import phone
import appkit
from appkit import W, BLACK, GREY, LIGHT, ACCENT, GREEN, RED

appkit._DIG3 = ".,?!'_#*+="        # ajoute des symboles fréquents au clavier
FICHIER = "wifi.json"
PAR_PAGE = 4


def lire():
    try:
        with open(FICHIER) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ecrire(donnees):
    try:
        with open(FICHIER, "w") as f:
            json.dump(donnees, f)
    except OSError:
        pass


class App(appkit.App):
    title = "Wi-Fi"

    def __init__(self):
        self.wlan = network.WLAN(network.STA_IF)
        self.wlan.active(True)
        self.reseaux = []                 # [(nom, signal, protégé)]
        self.page = 0
        self.essai = None                 # (nom, mot de passe, début)
        self.message = ""
        self.a_scanner = True

    def etat(self):
        if self.essai:
            return "Connexion à %s..." % self.essai[0][:20], ACCENT
        if self.message:
            return self.message, RED
        if self.wlan.isconnected():
            return "Connecté - IP %s" % self.wlan.ifconfig()[0], GREEN
        return "Non connecté", GREY

    def draw_etat(self):
        texte, couleur = self.etat()
        phone.fill_rect(0, 32, W, 26, appkit.BG)
        phone.text_c(texte, W // 2, 45, couleur, phone.SMALL)

    def draw(self):
        appkit.clear()
        self.draw_etat()
        debut = self.page * PAR_PAGE
        for i, (nom, signal, protege) in enumerate(self.reseaux[debut:debut + PAR_PAGE]):
            y = 60 + i * 34
            phone.round_rect(8, y, W - 16, 30, 6, LIGHT)
            phone.text_l(nom[:20], 18, y + 15, BLACK, phone.SMALL)
            phone.text_l("%d dBm%s" % (signal, " *" if protege else ""), W - 80, y + 15, BLACK, phone.TINY)
        appkit.button(6, 204, 92, 30, "Actualiser")
        appkit.button(102, 204, 94, 30, "Déconnecter", GREY)
        if len(self.reseaux) > PAR_PAGE:
            appkit.button(200, 204, 34, 30, ">")

    def scanner(self):
        self.a_scanner = False
        phone.fill_rect(0, 32, W, 26, appkit.BG)
        phone.text_c("Recherche des réseaux...", W // 2, 45, ACCENT, phone.SMALL)
        phone.flush()
        trouves = {}
        try:
            for r in self.wlan.scan():
                nom = r[0].decode("utf-8", "ignore")
                if nom and (nom not in trouves or r[3] > trouves[nom][1]):
                    trouves[nom] = (nom, r[3], r[4] != 0)
            self.message = "" if trouves else "Aucun réseau trouvé"
        except OSError:
            self.message = "Recherche impossible, réessayez"
        self.reseaux = sorted(trouves.values(), key=lambda r: -r[1])
        self.page = 0
        self.draw()

    def connecter(self, nom, protege):
        mdp = ""
        if protege:
            mdp = lire().get(nom)
            if mdp is None:
                mdp = appkit.prompt_text("Mot de passe", "")
                appkit.header(self.display_title())
                if not mdp:
                    self.draw()
                    return
        self.wlan.disconnect()
        if protege:
            self.wlan.connect(nom, mdp)
        else:
            self.wlan.connect(nom)
        self.message = ""
        self.essai = (nom, mdp, time.ticks_ms())
        self.draw()

    def on_tick(self, ms):
        if self.a_scanner:
            self.scanner()
            return
        if not self.essai:
            return
        nom, mdp, debut = self.essai
        duree = time.ticks_diff(ms, debut)
        if duree < 1500:                  # laisse le temps à l'état de changer
            return
        if self.wlan.isconnected():
            if mdp:
                connus = lire()
                connus[nom] = mdp
                ecrire(connus)
        elif self.wlan.status() < 0 or duree > 20000:
            connus = lire()               # oublie le mot de passe qui n'a pas marché
            if connus.pop(nom, None) is not None:
                ecrire(connus)
            self.wlan.disconnect()
            self.message = "Échec : vérifiez le mot de passe"
        else:
            return
        self.essai = None
        self.draw_etat()

    def on_tap(self, x, y):
        if self.essai:
            return
        if y >= 204:
            if x < 100:
                self.scanner()
            elif x < 198:
                self.wlan.disconnect()
                self.message = ""
                time.sleep_ms(200)
                self.draw_etat()
            elif len(self.reseaux) > PAR_PAGE:
                self.page = (self.page + 1) % ((len(self.reseaux) + PAR_PAGE - 1) // PAR_PAGE)
                self.draw()
            return
        if 60 <= y < 60 + PAR_PAGE * 34:
            i = self.page * PAR_PAGE + (y - 60) // 34
            if i < len(self.reseaux):
                self.connecter(self.reseaux[i][0], self.reseaux[i][2])
