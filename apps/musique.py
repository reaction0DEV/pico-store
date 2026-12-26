"""Musique : lit les fichiers .wav (16 bits) du dossier music/ sur un DAC I2S."""
import os
from machine import I2S, Pin
import phone
import appkit
from appkit import W, BLACK, GREY, WHITE, ACCENT, GREEN, RED

# Câblage du DAC (PCM5102) : BCK = GP6, LCK = GP7, DIN = GP8
BCK, LCK, DIN = 6, 7, 8
PAR_PAGE = 5


def lire_wav(f):
    """Renvoie (canaux, fréquence, taille des données), le fichier placé au début du son."""
    tete = f.read(12)
    if tete[:4] != b"RIFF" or tete[8:12] != b"WAVE":
        raise ValueError("pas un fichier WAV")
    format_ = None
    while True:
        h = f.read(8)
        if len(h) < 8:
            raise ValueError("WAV incomplet")
        taille = int.from_bytes(h[4:], "little")
        if h[:4] == b"data":
            break
        bloc = f.read(taille + (taille & 1))
        if h[:4] == b"fmt ":
            format_ = bloc
    if not format_ or format_[0] != 1 or format_[14] != 16 or format_[2] not in (1, 2):
        raise ValueError("il faut du WAV PCM 16 bits")
    return format_[2], int.from_bytes(format_[4:8], "little"), taille


class Lecteur:
    """Gardé dans appkit : la musique continue quand on quitte l'appli."""

    def __init__(self):
        self.audio = None
        self.f = None
        self.nom = None
        self.volume = 4                      # 0 à 6
        self.tampon = bytearray(8192)

    def jouer(self, nom):
        self.arreter()
        self.f = open("music/" + nom, "rb")
        canaux, frequence, self.reste = lire_wav(self.f)
        self.audio = I2S(0, sck=Pin(BCK), ws=Pin(LCK), sd=Pin(DIN), mode=I2S.TX, bits=16,
                         format=I2S.STEREO if canaux == 2 else I2S.MONO,
                         rate=frequence, ibuf=40000)
        self.nom = nom
        self.audio.irq(self.suite)           # écriture non bloquante
        self.suite(None)

    def suite(self, _):
        """Appelé par l'I2S quand il faut le bloc suivant."""
        if not self.f:
            return
        vue = memoryview(self.tampon)
        n = self.f.readinto(vue[:min(len(self.tampon), self.reste)]) if self.reste else 0
        n &= ~1
        if not n:
            self.f.close()
            self.f = self.nom = None
            return
        self.reste -= min(n, self.reste)
        if self.volume < 6:
            I2S.shift(buf=vue[:n], bits=16, shift=self.volume - 6)
        self.audio.write(vue[:n])

    def arreter(self):
        if self.f:
            self.f.close()
        self.f = self.nom = None
        if self.audio:
            self.audio.deinit()
            self.audio = None


def lecteur():
    l = getattr(appkit, "_lecteur", None)
    if l is None:
        l = appkit._lecteur = Lecteur()
    return l


class App(appkit.App):
    title_key = "app_musique"

    def __init__(self):
        try:
            os.mkdir("music")
        except OSError:
            pass
        self.titres = sorted(n for n in os.listdir("music") if n.lower().endswith(".wav"))
        self.page = 0
        self.message = ""
        self.lecteur = lecteur()
        self.affiche = self.lecteur.nom

    def pages(self):
        return max(1, (len(self.titres) + PAR_PAGE - 1) // PAR_PAGE)

    def draw(self):
        appkit.clear()
        self.affiche = self.lecteur.nom
        debut = self.page * PAR_PAGE
        for i, nom in enumerate(self.titres[debut:debut + PAR_PAGE]):
            y = 36 + i * 36
            actif = nom == self.lecteur.nom
            phone.round_rect(8, y, W - 16, 32, 6, ACCENT if actif else WHITE)
            phone.text_l(nom[:-4][:28], 16, y + 16, WHITE if actif else BLACK, phone.SMALL)
        if not self.titres:
            phone.text_c("Aucun fichier .wav", W // 2, 110, BLACK, phone.BOLD)
            phone.text_c("dans le dossier music/", W // 2, 135, GREY, phone.SMALL)
        if self.message:
            phone.text_c(self.message[:36], W // 2, 225, RED, phone.SMALL)
        appkit.button(8, 240, 64, 34, "Vol -", GREY)
        phone.text_c("Volume %d/6" % self.lecteur.volume, W // 2, 257, BLACK, phone.SMALL)
        appkit.button(168, 240, 64, 34, "Vol +", GREY)
        appkit.button(20, 282, 130, 32, "Arrêter", RED)
        if self.pages() > 1:
            appkit.button(160, 282, 60, 32, "%d/%d" % (self.page + 1, self.pages()), GREEN)

    def on_tick(self, ms):
        if self.affiche != self.lecteur.nom:
            self.draw()

    def on_swipe(self, sens):
        self.page = (self.page + sens) % self.pages()
        self.draw()

    def on_tap(self, x, y):
        self.message = ""
        if 36 <= y < 36 + PAR_PAGE * 36:
            i = self.page * PAR_PAGE + (y - 36) // 36
            if i >= len(self.titres):
                return
            try:
                self.lecteur.jouer(self.titres[i])
            except (OSError, ValueError) as e:
                self.lecteur.arreter()
                self.message = str(e)
        elif 240 <= y < 274:
            if x < 80:
                self.lecteur.volume = max(0, self.lecteur.volume - 1)
            elif x > 160:
                self.lecteur.volume = min(6, self.lecteur.volume + 1)
        elif y >= 282:
            if x < 155:
                self.lecteur.arreter()
            elif self.pages() > 1:
                self.page = (self.page + 1) % self.pages()
        self.draw()
