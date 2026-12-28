"""Sürüm kontrolü. Adres, guncelleme_adresi.txt içindeki surum.json bağlantısıdır."""
import json, os, shutil, urllib.parse, urllib.request

KLASOR = os.path.dirname(os.path.abspath(__file__))
IZINLI = {"luca-fis-aktarim.html", "uyumsoft_program.py", "guncelleme.py"}
yol = lambda ad: os.path.join(KLASOR, ad)

def oku(ad, yoksa=""):
    try:
        with open(yol(ad), encoding="utf-8-sig") as f:
            return f.read().strip()
    except OSError:
        return yoksa

def indir(adres):
    if not adres.startswith("https://"):
        raise ValueError("Güncelleme adresi https ile başlamalı")
    with urllib.request.urlopen(adres, timeout=15) as y:
        return y.read()

def kontrol():
    mevcut = int(oku("surum.txt", "1"))
    adres = oku("guncelleme_adresi.txt")
    sonuc = {"mevcut": mevcut, "yeni": None}
    if adres:
        m = json.loads(indir(adres).decode("utf-8-sig"))
        if int(m["surum"]) > mevcut:
            sonuc.update(yeni=int(m["surum"]), ozet=m.get("ozet", []), dosyalar=m["dosyalar"])
    return sonuc

def uygula():
    g = kontrol()
    if not g["yeni"]:
        return g
    if not set(g["dosyalar"]) <= IZINLI:
        raise ValueError("Güncellemede izin verilmeyen dosya var")
    adres = oku("guncelleme_adresi.txt")
    # Önce hepsini indir, yarım kalırsa hiçbir dosya değişmesin
    yeni = {ad: indir(urllib.parse.urljoin(adres, ad)) for ad in g["dosyalar"]}
    for ad, veri in yeni.items():
        if os.path.exists(yol(ad)):
            shutil.copy(yol(ad), yol(ad) + ".yedek")
        with open(yol(ad), "wb") as f:
            f.write(veri)
    with open(yol("surum.txt"), "w") as f:
        f.write(str(g["yeni"]))
    return g
