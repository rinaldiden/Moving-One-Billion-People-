#!/usr/bin/env python3
"""Client TeraBox minimo per i pacchi del maestro (Daniele 27/11/2026). Nessuna API ufficiale: usa le stesse chiamate
della pagina web, con la sessione salvata nel profilo Chrome degli agenti (login.py). Se TeraBox cambia qualcosa,
qui si rompe RUMOROSAMENTE (errno != 0 -> eccezione): mai un "caricato" non vero.

  carica(locale, remoto)   precreate (md5 di ogni blocco da 4 MB) -> blocchi su superfile2 -> create; verifica byte
  lista(cartella)          [{server_filename, size, isdir, path, md5}]
  mkdir(cartella)          crea la cartella (e le mancanti sopra)
  scarica(remoto, locale)  per rielaborare: un pacco alla volta
"""
import hashlib, json, os, time
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright

APP = {"app_id": "250528", "web": "1", "channel": "dubox", "clienttype": "0"}
BLOCCO = 4 * 1024 * 1024
WWW = "https://www.terabox.com"


class TeraBox:
    def __init__(self):
        tok = {}
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(os.path.expanduser("~/.claude_pw_profile"), channel="chrome",
                                                       headless=True, args=["--disable-blink-features=AutomationControlled"])
            pg = ctx.new_page()

            def guarda(r):
                if "jsToken=" in r.url and "jsToken" not in tok:
                    tok["jsToken"] = r.url.split("jsToken=")[1].split("&")[0]
            pg.on("request", guarda)
            pg.goto(WWW + "/main?category=all", timeout=60000)
            for _ in range(30):
                if "jsToken" in tok:
                    break
                pg.wait_for_timeout(500)
            if "login" in pg.url or "jsToken" not in tok:
                raise RuntimeError("TeraBox: sessione scaduta -> rilancia terabox/login.py")
            self.bdstoken = pg.evaluate("() => (window.locals && (locals.bdstoken || (locals.get && locals.get('bdstoken')))) || ''")
            ua = pg.evaluate("() => navigator.userAgent")
            cookies = ctx.cookies(WWW)
            ctx.close()
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": ua, "Referer": WWW + "/main", "Origin": WWW})
        for c in cookies:
            self.s.cookies.set(c["name"], c["value"], domain=c["domain"])
        self.q = dict(APP, jsToken=tok["jsToken"])

    def _ok(self, r, cosa):
        r.raise_for_status()
        j = r.json()
        if j.get("errno", j.get("error_code", 0)) != 0:
            raise RuntimeError(f"TeraBox {cosa}: {json.dumps(j)[:300]}")
        return j

    def lista(self, cartella):
        out, pag = [], 1
        while True:
            j = self.s.get(WWW + "/api/list", params=dict(self.q, dir=cartella, num=1000, page=pag, order="name"), timeout=60)
            j = j.json()
            if j.get("errno") == -9:                 # cartella che non c'e'
                return []
            if j.get("errno"):
                raise RuntimeError(f"TeraBox lista {cartella}: {j}")
            out += j.get("list", [])
            if len(j.get("list", [])) < 1000:
                return out
            pag += 1

    def mkdir(self, cartella):
        d = {"path": cartella, "isdir": "1", "block_list": "[]"}
        j = self.s.post(WWW + "/api/create", params=dict(self.q, a="commit", bdstoken=self.bdstoken), data=d, timeout=60).json()
        if j.get("errno") not in (0, -8):            # -8 = esiste gia'
            raise RuntimeError(f"TeraBox mkdir {cartella}: {j}")

    def _host(self):
        try:
            j = self.s.get("https://d.terabox.com/rest/2.0/pcs/file", params=dict(self.q, method="locateupload"), timeout=30).json()
            return j.get("host") or "c-jp.terabox.com"
        except Exception:
            return "c-jp.terabox.com"

    def carica(self, locale, remoto, avanzamento=None, sovrascrivi=False):
        """07/12 (Daniele: "terabox non deve fermarsi mai"): RIPRESA. Lo stato del caricamento (uploadid + blocchi gia'
        mandati) sta accanto al file in <file>.carico.json: se cade la rete o il processo muore, al giro dopo si riparte
        dai blocchi mancanti, non da zero. Se TeraBox non accetta piu' il vecchio uploadid si ricomincia pulito.
        sovrascrivi=True: un file con lo stesso nome ma byte diversi (pacco rifatto, mai verificato) viene sostituito
        (rtype 3) invece di finire accanto rinominato e non essere mai verificato (20261201+agg7, 05-07/12)."""
        locale = Path(locale)
        n = locale.stat().st_size
        md5 = []
        with locale.open("rb") as f:
            while True:
                b = f.read(BLOCCO)
                if not b:
                    break
                md5.append(hashlib.md5(b).hexdigest())
        mt = str(int(locale.stat().st_mtime))
        rtype = "3" if sovrascrivi else "1"
        base = {"path": remoto, "size": str(n), "block_list": json.dumps(md5), "local_mtime": mt}
        cartella = remoto.rsplit("/", 1)[0]
        stato_f = locale.with_name(locale.name + ".carico.json")
        prima = {}
        try:
            prima = json.loads(stato_f.read_text())
        except (OSError, ValueError):
            pass
        ripresa = prima.get("remoto") == remoto and prima.get("byte") == n and prima.get("md5") == md5 and prima.get("uploadid")
        if ripresa:
            uid, fatti = prima["uploadid"], set(prima.get("fatti", []))
            mancano = [i for i in range(len(md5)) if i not in fatti]
            print(f"    ripresa di {locale.name}: {len(fatti)}/{len(md5)} blocchi gia' su TeraBox", flush=True)
        else:
            j = self._ok(self.s.post(WWW + "/api/precreate", params=dict(self.q, bdstoken=self.bdstoken),
                                     data=dict(base, autoinit="1", isdir="0", rtype=rtype,
                                               target_path=cartella + "/"), timeout=120), "precreate")
            if j.get("return_type") == 2:            # 2 = TeraBox ha gia' il file (caricamento istantaneo)
                uid = None
            else:
                uid, fatti = j["uploadid"], set()
                mancano = j.get("block_list", list(range(len(md5)))) or list(range(len(md5)))
        if uid:
            host = self._host()

            def salva():
                stato_f.write_text(json.dumps({"remoto": remoto, "byte": n, "md5": md5, "uploadid": uid,
                                               "fatti": sorted(fatti), "quando": time.strftime("%Y-%m-%dT%H:%M:%S")}))
            salva()
            with locale.open("rb") as f:
                for i in mancano:
                    f.seek(i * BLOCCO)
                    b = f.read(BLOCCO)
                    for tent in range(8):
                        try:
                            r = self.s.post(f"https://{host}/rest/2.0/pcs/superfile2",
                                            params=dict(self.q, method="upload", type="tmpfile", path=remoto,
                                                        uploadid=uid, uploadsign="0", partseq=str(i)),
                                            files={"file": ("blob", b)}, timeout=300)
                            jj = r.json()
                            if jj.get("md5") and jj["md5"] != md5[i]:
                                raise RuntimeError(f"blocco {i}: md5 {jj['md5']} != {md5[i]}")
                            if r.status_code == 200 and "error_code" not in jj:
                                break
                            raise RuntimeError(str(jj)[:200])
                        except Exception as e:
                            if tent == 7:
                                if ripresa:          # forse il vecchio uploadid non vale piu': al giro dopo da capo
                                    stato_f.unlink(missing_ok=True)
                                raise RuntimeError(f"TeraBox blocco {i} di {remoto}: {e}")
                            time.sleep(min(120, 5 * 2 ** tent))
                    fatti.add(i)
                    if len(fatti) % 5 == 0 or len(fatti) == len(md5):
                        salva()
                    if avanzamento:
                        avanzamento(i + 1, len(md5))
            salva()
            # 07/12: su un file da 2 GB il "create" (TeraBox riunisce i blocchi) ha superato i 120 s -> ReadTimeout e tutto
            # il caricamento perso. Ora attesa piu' lunga e, se cade, prima si guarda se il file c'e' gia' con i byte giusti,
            # poi si ritenta il create con lo stesso uploadid (i blocchi sono gia' sul server).
            for tent in range(4):
                try:
                    self._ok(self.s.post(WWW + "/api/create", params=dict(self.q, isdir="0", rtype=rtype, bdstoken=self.bdstoken),
                                         data=dict(base, isdir="0", uploadid=uid, rtype=rtype,
                                                   target_path=cartella + "/"), timeout=600), "create")
                    break
                except RuntimeError as e:            # TeraBox ha risposto con un errore (es. uploadid scaduto)
                    if ripresa:
                        stato_f.unlink(missing_ok=True)  # il vecchio caricamento non vale piu': si rifa' da capo, subito
                        return self.carica(locale, remoto, avanzamento, sovrascrivi)
                    raise
                except requests.exceptions.RequestException as e:
                    time.sleep(30 * (tent + 1))
                    su = [x for x in self.lista(cartella) if x.get("path") == remoto]
                    if su and int(su[0]["size"]) == n:
                        break
                    if tent == 3:
                        raise RuntimeError(f"TeraBox create di {remoto}: {e}")
        # verifica: il file c'e' con gli stessi byte (gli md5 dei blocchi li ha gia' controllati il server)
        su = [x for x in self.lista(cartella) if x.get("path") == remoto]
        if not su or int(su[0]["size"]) != n:
            raise RuntimeError(f"TeraBox: {remoto} non verificato (su TeraBox: {su[:1]})")
        stato_f.unlink(missing_ok=True)
        return su[0]

    def flusso(self, remoto):
        """04/12: il pacco come flusso HTTP (per leggere solo l'inizio di un tar.gz e fermarsi)."""
        j = self._ok(self.s.get(WWW + "/api/filemetas", params=dict(self.q, target=json.dumps([remoto]), dlink="1"),
                                timeout=60), "filemetas")
        r = self.s.get(j["info"][0]["dlink"], stream=True, timeout=300, allow_redirects=True)
        r.raise_for_status()
        r.raw.decode_content = False
        return r

    def scarica(self, remoto, locale):
        su = [x for x in self.lista(remoto.rsplit("/", 1)[0]) if x.get("path") == remoto]
        if not su:
            raise RuntimeError(f"TeraBox: {remoto} non c'e'")
        j = self._ok(self.s.get(WWW + "/api/filemetas", params=dict(self.q, target=json.dumps([remoto]), dlink="1"),
                                timeout=60), "filemetas")
        url = j["info"][0]["dlink"]
        tot = int(su[0]["size"])
        # 30/11: RIPRESA dal punto raggiunto (Range) + nuovi tentativi: TeraBox va a ~8 MB/min e cade per timeout; prima
        # ogni caduta ripartiva da zero e un pacco da 1,7 GB non finiva mai. La taglia si controlla alla fine (e riscarica.py
        # controlla lo sha256 di ogni file del manifest).
        for tentativo in range(30):
            gia = Path(locale).stat().st_size if Path(locale).exists() else 0
            if gia >= tot:
                break
            try:
                hdr = {"Range": f"bytes={gia}-"} if gia else {}
                with self.s.get(url, stream=True, timeout=300, allow_redirects=True, headers=hdr) as r:
                    r.raise_for_status()
                    if gia and r.status_code != 206:
                        gia = 0                                  # il server non riprende: si riparte da capo
                    with open(locale, "ab" if gia else "wb") as f:
                        for b in r.iter_content(8 << 20):
                            f.write(b)
            except requests.exceptions.RequestException as e:
                print(f"  scarico interrotto a {Path(locale).stat().st_size if Path(locale).exists() else 0} byte "
                      f"({e.__class__.__name__}), riprendo (tentativo {tentativo + 1})", flush=True)
                time.sleep(10)
        if Path(locale).stat().st_size != tot:
            raise RuntimeError(f"TeraBox: scaricato {locale} incompleto")
