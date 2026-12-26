"""Lancé par GitHub Actions : publie les nouvelles versions dans la release "store".
Un fichier déjà publié n'est jamais remplacé : son compteur de téléchargements est conservé."""
import json
import shutil
import subprocess
import tempfile

with open("catalog.json", encoding="utf-8") as f:
    catalogue = json.load(f)
vue = subprocess.check_output(["gh", "release", "view", "store", "--json", "assets"])
publies = {a["name"] for a in json.loads(vue)["assets"]}
with tempfile.TemporaryDirectory() as d:
    for a in catalogue:
        nom = "%s-%s.py" % (a["id"], a["version"])
        if nom not in publies:
            shutil.copy("apps/%s.py" % a["id"], "%s/%s" % (d, nom))
            subprocess.check_call(["gh", "release", "upload", "store", "%s/%s" % (d, nom)])
            print("publié :", nom)
