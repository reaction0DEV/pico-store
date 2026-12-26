"""Dé : touchez l'écran pour lancer."""
import random
import phone
import appkit
from appkit import W, WHITE, BLACK, GREY

POINTS = {1: (4,), 2: (0, 8), 3: (0, 4, 8), 4: (0, 2, 6, 8),
          5: (0, 2, 4, 6, 8), 6: (0, 2, 3, 5, 6, 8)}


class App(appkit.App):
    title = "Dé"
    valeur = 1

    def draw(self):
        appkit.clear()
        phone.round_rect(50, 80, 140, 140, 18, WHITE)
        for p in POINTS[self.valeur]:
            phone.circle(85 + (p % 3) * 35, 115 + (p // 3) * 35, 11, BLACK)
        phone.text_c("Touchez pour lancer", W // 2, 260, GREY, phone.SMALL)

    def on_tap(self, x, y):
        self.valeur = 1 + random.getrandbits(16) % 6
        self.draw()
