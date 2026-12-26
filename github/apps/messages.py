"""Messages : discussion entre la Pico et un navigateur sur le même Wi-Fi."""
import json
import random
import socket
import time
import network
import phone
import appkit
from appkit import W, WHITE, BLACK, GREY, LIGHT, ACCENT, GREEN, RED

FICHIER = "messages.json"
CODE_FICHIER = "messages_code.txt"
MAX_MSG = 30                # nombre de messages conservés
MAX_TXT = 200               # longueur maximale d'un message
HAUT, BAS = 68, 274         # zone de la conversation

PAGE = """<!doctype html><html lang=fr><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Messages Pico</title><style>
body{margin:0;font:16px sans-serif;background:#ececec;padding:8px 8px 70px}
div{margin:6px 0;padding:8px 12px;border-radius:12px;background:#fff;
max-width:80%;width:fit-content;overflow-wrap:anywhere}
.moi{margin-left:auto;background:#5a46c8;color:#fff}
form{position:fixed;bottom:0;left:0;right:0;display:flex;gap:6px;
padding:8px;background:#fff}
input{flex:1;font-size:16px;padding:10px}button{font-size:16px;padding:10px}
</style><main id=l></main><form id=f><input id=t maxlength=200
autocomplete=off placeholder="Message"><button>Envoyer</button></form>
<script>
var base=location.pathname.replace(/\\/+$/,''),vu='';
async function maj(){try{var r=await fetch(base+'/m'),s=await r.text();
if(s!=vu){vu=s;l.textContent='';for(var m of JSON.parse(s)){
var d=document.createElement('div');d.textContent=m[1];
if(m[0]=='tel')d.className='moi';l.appendChild(d)}
scrollTo(0,document.body.scrollHeight)}}catch(e){}}
f.onsubmit=async function(e){e.preventDefault();var v=t.value.trim();
if(!v)return;try{var r=await fetch(base+'/s',{method:'POST',body:v});
if(r.ok){t.value='';maj()}}catch(e){alert('Pico injoignable')}};
maj();setInterval(maj,3000)
</script></html>"""


def lire_messages():
    try:
        with open(FICHIER) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def lire_code():
    try:
        with open(CODE_FICHIER) as f:
            code = f.read().strip()
        if len(code) == 4:
            return code
    except OSError:
        pass
    code = str(1000 + random.getrandbits(13) % 9000)
    try:
        with open(CODE_FICHIER, "w") as f:
            f.write(code)
    except OSError:
        pass
    return code


def serveur():
    """Le serveur est gardé dans appkit : il est réutilisé à chaque ouverture."""
    s = getattr(appkit, "_serveur_messages", None)
    if s is None:
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(socket.getaddrinfo("0.0.0.0", 80)[0][-1])
        s.listen(4)
        s.setblocking(False)
        appkit._serveur_messages = s
    return s


class App(appkit.App):
    title = "Messages"

    def __init__(self):
        self.messages = lire_messages()
        self.code = lire_code()
        self.clients = []           # [socket, données reçues, début]
        self.ip = None
        self.erreur = ""
        self.srv = None
        self.verif = time.ticks_ms()
        self.wlan = network.WLAN(network.STA_IF)
        self.wlan.active(True)
        if not self.wlan.isconnected():
            self.reconnecter()
        try:
            self.srv = serveur()
        except OSError:
            self.erreur = "Serveur impossible, redémarrez"

    def reconnecter(self):
        """Essaie le premier réseau connu et visible."""
        try:
            with open("wifi.json") as f:
                connus = json.load(f)
            for r in self.wlan.scan():
                nom = r[0].decode("utf-8", "ignore")
                if nom in connus:
                    self.wlan.connect(nom, connus[nom])
                    return
        except (OSError, ValueError):
            pass

    def ajouter(self, auteur, texte):
        texte = " ".join(texte.split())[:MAX_TXT]
        if not texte:
            return
        self.messages.append([auteur, texte])
        del self.messages[:-MAX_MSG]
        self.sauver()

    def sauver(self):
        try:
            with open(FICHIER, "w") as f:
                json.dump(self.messages, f)
        except OSError:
            pass

    # ----- affichage
    def draw_adresse(self):
        self.ip = self.wlan.ifconfig()[0] if self.wlan.isconnected() else None
        phone.fill_rect(0, 30, W, 36, WHITE)
        if self.erreur:
            phone.text_c(self.erreur, W // 2, 48, RED, phone.SMALL)
        elif self.ip:
            phone.text_c("Sur le téléphone, ouvrir :", W // 2, 39, GREY,
                         phone.TINY)
            phone.text_c("http://%s/%s" % (self.ip, self.code), W // 2, 55,
                         BLACK, phone.BOLD)
        else:
            phone.text_c("Pas de Wi-Fi (voir l'appli Wi-Fi)", W // 2, 48,
                         RED, phone.SMALL)

    def couper(self, texte):
        lignes, ligne = [], ""
        for mot in texte.split():
            essai = ligne + " " + mot if ligne else mot
            if phone.text_w(essai, phone.SMALL) <= 180:
                ligne = essai
                continue
            if ligne:
                lignes.append(ligne)
            ligne = mot
            while phone.text_w(ligne, phone.SMALL) > 180:
                k = len(ligne) - 1
                while k > 1 and phone.text_w(ligne[:k], phone.SMALL) > 180:
                    k -= 1
                lignes.append(ligne[:k])
                ligne = ligne[k:]
        if ligne:
            lignes.append(ligne)
        return lignes

    def draw_messages(self):
        phone.fill_rect(0, HAUT - 2, W, BAS - HAUT + 4, appkit.BG)
        bas = BAS
        for auteur, texte in reversed(self.messages):
            lignes = self.couper(texte)
            maxi = (bas - HAUT - 8) // 15
            if maxi < 1:
                break
            lignes = lignes[:maxi]
            h = len(lignes) * 15 + 8
            larg = max([phone.text_w(s, phone.SMALL) for s in lignes]) + 16
            x = W - larg - 6 if auteur == "pico" else 6
            phone.round_rect(x, bas - h, larg, h, 8,
                             ACCENT if auteur == "pico" else WHITE)
            for i, s in enumerate(lignes):
                phone.text_l(s, x + 8, bas - h + 11 + i * 15,
                             WHITE if auteur == "pico" else BLACK, phone.SMALL)
            bas -= h + 4
        if not self.messages:
            phone.text_c("Aucun message", W // 2, 160, GREY, phone.SMALL)

    def draw(self):
        appkit.clear()
        self.draw_adresse()
        self.draw_messages()
        appkit.button(8, 282, 130, 32, "Écrire", GREEN)
        appkit.button(146, 282, 86, 32, "Effacer", GREY)

    # ----- réseau (jamais bloquant)
    def on_tick(self, ms):
        if time.ticks_diff(ms, self.verif) > 2000:
            self.verif = ms
            ip = self.wlan.ifconfig()[0] if self.wlan.isconnected() else None
            if ip != self.ip:
                self.draw_adresse()
        if not self.srv:
            return
        try:
            c = self.srv.accept()[0]
            c.setblocking(False)
            self.clients.append([c, b"", ms])
            if len(self.clients) > 4:
                self.clients.pop(0)[0].close()
        except OSError:
            pass
        for cl in self.clients[:]:
            try:
                bloc = cl[0].recv(512)
            except OSError:
                bloc = None
            if bloc:
                cl[1] += bloc
            fini = self.requete(cl[0], cl[1])
            if (fini or bloc == b"" or len(cl[1]) > 4000
                    or time.ticks_diff(ms, cl[2]) > 3000):
                cl[0].close()
                self.clients.remove(cl)

    def requete(self, c, data):
        """Répond si la requête est complète ; renvoie True dans ce cas."""
        fin = data.find(b"\r\n\r\n")
        if fin < 0:
            return False
        entete = data[:fin].split(b"\r\n")
        lg = 0
        for ligne in entete[1:]:
            if ligne.lower().startswith(b"content-length:"):
                try:
                    lg = int(ligne[15:])
                except ValueError:
                    pass
        corps = data[fin + 4:]
        if len(corps) < lg and lg < 3000:
            return False
        try:
            methode, chemin = entete[0].split()[:2]
            chemin = chemin.decode()
        except (ValueError, UnicodeError):
            return True
        base = "/" + self.code
        statut, genre, rep = "200 OK", "text/plain", ""
        if chemin in (base, base + "/"):
            genre, rep = "text/html", PAGE
        elif chemin == base + "/m":
            genre, rep = "application/json", json.dumps(self.messages)
        elif chemin == base + "/s" and methode == b"POST" and lg < 3000:
            try:
                self.ajouter("tel", corps.decode())
                self.draw_messages()
            except UnicodeError:
                statut = "400 Bad Request"
        else:
            statut, rep = "404 Not Found", "Adresse ou code incorrect"
        rep = rep.encode()
        try:
            c.settimeout(2)
            c.sendall(("HTTP/1.0 %s\r\nContent-Type: %s; charset=utf-8\r\n"
                       "Content-Length: %d\r\nCache-Control: no-store\r\n"
                       "Connection: close\r\n\r\n"
                       % (statut, genre, len(rep))).encode())
            c.sendall(rep)
        except OSError:
            pass
        return True

    # ----- tactile
    def on_tap(self, x, y):
        if y < 282:
            return
        if x < 142:
            texte = appkit.prompt_text("Message", "")
            appkit.header(self.display_title())
            if texte:
                self.ajouter("pico", texte)
        else:
            self.messages = []
            self.sauver()
        self.draw()
