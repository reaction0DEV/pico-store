"""Chronomètre : marche / arrêt / remise à zéro."""
import time
import phone
import appkit
from appkit import W, BLACK, GREY, GREEN, RED


class App(appkit.App):
    title = "Chrono"

    def __init__(self):
        self.cumul = 0
        self.depart = None
        self.affiche = None

    def temps(self):
        if self.depart is None:
            return self.cumul
        return self.cumul + time.ticks_diff(time.ticks_ms(), self.depart)

    def draw_temps(self):
        d = self.temps() // 100
        texte = "%02d:%02d.%d" % (d // 600, d // 10 % 60, d % 10)
        if texte != self.affiche:
            self.affiche = texte
            phone.fill_rect(0, 100, W, 40, appkit.BG)
            phone.text_c(texte, W // 2, 120, BLACK, phone.BOLD)

    def draw(self):
        appkit.clear()
        self.affiche = None
        self.draw_temps()
        marche = self.depart is not None
        appkit.button(20, 200, 96, 44, "Arrêt" if marche else "Départ", RED if marche else GREEN)
        appkit.button(124, 200, 96, 44, "Zéro", GREY)

    def on_tick(self, ms):
        self.draw_temps()

    def on_tap(self, x, y):
        if not 200 <= y < 244:
            return
        if x < 120:
            if self.depart is None:
                self.depart = time.ticks_ms()
            else:
                self.cumul, self.depart = self.temps(), None
        else:
            self.cumul, self.depart = 0, None
        self.draw()
