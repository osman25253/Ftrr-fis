"""Uyumsoft'tan faturaları çeken yerel program. Sadece bu bilgisayardan erişilir."""
import calendar, datetime, json, os, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
import guncelleme
from zeep import Client, helpers
from zeep.wsse.username import UsernameToken

WSDL = "https://efatura.uyumsoft.com.tr/Services/Integration?wsdl"
SAYFA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "luca-fis-aktarim.html")
ADRES = "127.0.0.1:8765"

def xmller(o):
    """Yanıtın içindeki tüm fatura XML'lerini bulur."""
    if isinstance(o, dict):
        for v in o.values(): yield from xmller(v)
    elif isinstance(o, list):
        for v in o: yield from xmller(v)
    elif isinstance(o, bytes) and b"Invoice" in o:
        yield o.decode("utf-8-sig", "replace")

def sorgu(client, islem, degerler):
    """WSDL'deki sorgu tipinde bulunan alanları doldurur."""
    tip = client.service._binding.get(islem).input.body.type.elements[0][1].type
    alanlar = [a for a, _ in tip.elements] + [a for a, _ in tip.attributes]
    return tip(**{k: v for k, v in degerler.items() if k in alanlar})

def cek(kullanici, sifre, yil, ay):
    client = Client(WSDL, wsse=UsernameToken(kullanici, sifre))
    bas = datetime.datetime(yil, ay, 1)
    son = datetime.datetime(yil, ay, calendar.monthrange(yil, ay)[1], 23, 59, 59)
    sonuc = []
    for islem in ("GetInboxInvoicesData", "GetOutboxInvoicesData"):
        onceki = None
        for sayfa in range(500):
            q = sorgu(client, islem, {"PageIndex": sayfa, "PageSize": 20,
                "ExecutionStartDate": bas, "ExecutionEndDate": son,
                "SetTaken": False, "OnlyNewestInvoices": False})
            y = helpers.serialize_object(getattr(client.service, islem)(q), dict)
            if isinstance(y, dict) and y.get("IsSucceded") is False:
                raise RuntimeError(y.get("Message") or "Uyumsoft isteği reddetti")
            parti = list(xmller(y))
            if not parti or parti == onceki: break
            sonuc += parti
            onceki = parti
    return sonuc

class Sunucu(BaseHTTPRequestHandler):
    def gonder(self, kod, tur, veri):
        self.send_response(kod)
        self.send_header("Content-Type", tur + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(veri)

    def do_GET(self):
        if self.path == "/guncelleme":
            try:
                y = guncelleme.kontrol()
            except Exception as e:
                y = {"hata": str(e)}
            return self.gonder(200, "application/json", json.dumps(y).encode())
        with open(SAYFA, "rb") as f:
            self.gonder(200, "text/html", f.read())

    def do_POST(self):
        # Başka sitelerin bu programı kullanmasını engeller
        if self.headers.get("Host") != ADRES or self.headers.get("X-Yerel") != "1":
            return self.gonder(403, "text/plain", b"")
        if self.path == "/guncelle":
            try:
                y = guncelleme.uygula()
            except Exception as e:
                y = {"hata": str(e)}
            return self.gonder(200, "application/json", json.dumps(y).encode())
        try:
            g = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            y = {"faturalar": cek(g["kullanici"], g["sifre"], int(g["yil"]), int(g["ay"]))}
        except Exception as e:
            y = {"hata": str(e)}
        self.gonder(200, "application/json", json.dumps(y).encode())

if __name__ == "__main__":
    sunucu = HTTPServer(("127.0.0.1", 8765), Sunucu)
    webbrowser.open("http://" + ADRES)
    sunucu.serve_forever()
