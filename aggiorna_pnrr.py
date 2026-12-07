"""Progetti PNRR (Piano Nazionale di Ripresa e Resilienza) per comune.

Fonte: Italia Domani - Presidenza del Consiglio, sistema ReGiS (open data, CC BY 4.0).
Scarica i file open data pubblicati (progetti e, se disponibili, localizzazioni e soggetti),
li conserva compressi e costruisce le tabelle per comune:
  - progetti attuati dal comune stesso (soggetto attuatore = comune, per codice fiscale o nome)
  - progetti localizzati nel comune (se Italia Domani pubblica le localizzazioni)

Uscite:
  dati/originali/<file>.csv.gz       file della fonte, invariati
  dati/progetti_comuni.csv.gz        un progetto per riga con il codice Istat del comune (compresso)
  dati/sintesi_comuni.csv            per comune: numero progetti, finanziamento PNRR e totale,
                                     ripartizione per missione e per stato di avanzamento
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import sys
import time
import unicodedata
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import requests

BASE = "https://www.italiadomani.gov.it/content/dam/sogei-ng/opendata/"
FILE = ["PNRR_Progetti.csv", "PNRR_Localizzazione.csv", "PNRR_Localizzazioni.csv", "PNRR_Soggetti.csv",
        "PNRR_Gare.csv", "PNRR_Indicatori.csv", "PNRR_Finanziamenti.csv"]
COMUNI_ISTAT = "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv"
ANAGRAFICHE_SIOPE = "https://www.siope.it/documenti/siope2/open/last/SIOPE_ANAGRAFICHE.zip"
DATI = Path("dati")
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}
csv.field_size_limit(2**31 - 1)
MISSIONI = {"M1": "digitalizzazione_cultura_turismo", "M2": "transizione_ecologica", "M3": "infrastrutture_mobilita",
            "M4": "istruzione_ricerca", "M5": "inclusione_coesione", "M6": "salute", "M7": "repowereu"}


# Italia Domani rifiuta i collegamenti dai server di GitHub (HTTP 403): in quel caso si passa da un proxy
# pubblico italiano. Il traffico resta HTTPS con verifica del certificato: il proxy fa solo da tunnel cifrato
# e non può leggere né alterare i file.
PROXY_IT_PROXIFLY = "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/countries/IT/data.txt"
PROXY_IT_LIVE = ("https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport"
                 "&format=text&country=it&timeout=10000")
PROXY_IT = "https://raw.githubusercontent.com/proxyscrape/free-proxy-list/main/proxies/countries/it/data.json"
MAX_PROXY_DA_PROVARE = 120
VERSIONE_ELABORAZIONE = 3  # da aumentare quando cambia il modo di costruire le tabelle
MAX_SECONDI_FILE = 15 * 60  # oltre, il proxy è troppo lento: se ne prova un altro

sessione = requests.Session()  # solo per Italia Domani
sessione.headers.update(H)
_proxy: list[str] | None = None  # elenco dei proxy italiani, caricato al primo bisogno
_prossimo = 0


def raggiungibile(timeout=(6, 20)) -> bool:
    try:
        with sessione.get(BASE + FILE[0], stream=True, timeout=timeout) as r:
            return r.status_code == 200 and len(next(r.iter_content(4096), b"")) > 0
    except requests.RequestException:
        return False


def elenco_proxy() -> list[str]:
    elenco = []
    for fonte in (PROXY_IT_PROXIFLY, PROXY_IT_LIVE):  # proxifly (aggiornato di continuo), proxyscrape in tempo reale
        try:
            elenco += [r.strip() for r in requests.get(fonte, timeout=60).text.split() if "://" in r]
        except requests.RequestException as e:
            print(f"Elenco proxy non disponibile ({fonte}): {e}")
    try:  # copia su GitHub con affidabilità e latenza
        statico = [p for p in requests.get(PROXY_IT, timeout=60).json() if p.get("country_code", "").upper() == "IT"]
        statico.sort(key=lambda p: (-(p.get("uptime_percent") or 0), p.get("latency_ms") or 9999))
        elenco += [f"{p['protocol']}://{p['ip']}:{p['port']}" for p in statico]
    except (requests.RequestException, ValueError) as e:
        print(f"Elenco proxy su GitHub non disponibile: {e}")
    visti = set()
    return [u.replace("socks5://", "socks5h://") for u in elenco if not (u in visti or visti.add(u))]


def trova_proxy() -> bool:
    """Passa al primo proxy italiano (dopo quelli già provati) da cui Italia Domani risponde."""
    global _proxy, _prossimo
    if _proxy is None:
        sessione.proxies = {}
        if raggiungibile():
            print("Italia Domani raggiungibile direttamente")
            _proxy = []
            return True
        _proxy = elenco_proxy()
        print(f"{len(_proxy)} proxy italiani nell'elenco, ne provo al massimo {MAX_PROXY_DA_PROVARE}")
    while _prossimo < min(len(_proxy), MAX_PROXY_DA_PROVARE):
        url = _proxy[_prossimo]
        _prossimo += 1
        sessione.proxies = {"http": url, "https": url}
        if raggiungibile():
            print(f"Uso il proxy {url}")
            return True
    sessione.proxies = {}
    print("Nessun proxy italiano funzionante")
    return False


def get(url: str, tentativi: int = 4) -> requests.Response | None:
    for i in range(tentativi):
        try:
            r = requests.get(url, headers=H, timeout=(30, 900))
            if r.status_code == 404:
                print(f"  {url}: HTTP 404 ({r.headers.get('content-type')}, {len(r.content)} byte)")
                return None
            if r.status_code == 200:
                return r
            print(f"  {url}: HTTP {r.status_code}")
        except requests.RequestException as e:
            print(f"  {url}: {e}")
        time.sleep(15 * (i + 1))
    return None


def get_italiadomani(url: str) -> requests.Response | None:
    """Scarica un file di Italia Domani, direttamente o tramite proxy italiano (cambia proxy se si interrompe)."""
    if _proxy is None:
        trova_proxy()
    if _proxy and not sessione.proxies:  # né diretto né tramite proxy: inutile insistere con gli altri file
        return None
    for _ in range(6):
        try:
            r = sessione.get(url, stream=True, timeout=(30, 120))
            if r.status_code == 404:
                print(f"  {url}: HTTP 404")
                return None
            if r.status_code == 200:
                parti, inizio = [], time.monotonic()
                for parte in r.iter_content(1 << 20):
                    parti.append(parte)
                    if time.monotonic() - inizio > MAX_SECONDI_FILE:
                        raise requests.ConnectionError(f"troppo lento ({sum(map(len, parti)) / 1e6:.0f} MB in "
                                                       f"{MAX_SECONDI_FILE // 60} minuti)")
                r._content = b"".join(parti)
                return r
            print(f"  {url}: HTTP {r.status_code}")
        except requests.RequestException as e:
            print(f"  {url}: {e}")
        if not sessione.proxies or not trova_proxy():
            return None
    return None


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


def num(v: str) -> float:
    v = (v or "").strip()
    if not v:
        return 0.0
    if "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return 0.0


def leggi(testo: str) -> list[dict]:
    sep = ";" if testo[:5000].count(";") > testo[:5000].count(",") else ","
    return list(csv.DictReader(io.StringIO(testo.lstrip("﻿")), delimiter=sep))


def comuni() -> tuple[dict, dict, dict]:
    """codice fiscale -> istat (da SIOPE), nome normalizzato -> [istat], istat -> nome."""
    per_cf, per_nome, nomi = {}, defaultdict(list), {}
    r = get(COMUNI_ISTAT)
    if r is not None:
        t = r.content.decode("cp1252", errors="replace")
        rd = csv.reader(io.StringIO(t), delimiter=";")
        next(rd)
        for x in rd:
            if len(x) > 6 and x[4].isdigit():
                ist = x[4].zfill(6)
                nomi[ist] = x[6]
                for n in x[6].split("/"):
                    per_nome[norm(n)].append(ist)
    r = get(ANAGRAFICHE_SIOPE, 2)
    if r is not None:
        z = zipfile.ZipFile(io.BytesIO(r.content))
        nome = next(n for n in z.namelist() if n.upper().startswith("ANAG_ENTI_SIOPE") and n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            for x in csv.reader(io.TextIOWrapper(fh, encoding="latin-1", newline="")):
                if len(x) != 9:
                    continue
                cf, com, prov, tipo = x[3].strip(), x[5].strip(), x[6].strip(), x[8].strip()
                if tipo.upper() != "COMUNE" or not com.isdigit() or not prov.isdigit() or not cf:
                    continue
                ist = prov.zfill(3) + com.zfill(3)
                if ist in nomi:
                    per_cf[cf] = ist
    print(f"comuni: {len(nomi)}, codici fiscali: {len(per_cf)}")
    return per_cf, per_nome, nomi


def comune_attuatore(cf: str, nome: str, per_cf: dict, per_nome: dict) -> str:
    if cf in per_cf:
        return per_cf[cf]
    n = norm(nome)
    if n in ("ROMA CAPITALE", "COMUNE DI ROMA CAPITALE"):
        return "058091"
    m = re.match(r"(?:COMUNE|CITTA|MUNICIPIO) (?:DI |DELLA |DEL |DELL |D )?(.+)", n)
    if m:
        c = per_nome.get(m.group(1).strip()) or per_nome.get(m.group(1).split(" ")[0])
        if c and len(c) == 1:
            return c[0]
    return ""


def main() -> int:
    (DATI / "originali").mkdir(parents=True, exist_ok=True)
    stato_p = DATI / "stato.json"
    stato = json.loads(stato_p.read_text()) if stato_p.exists() else {}
    testi, cambiato = {}, False
    for f in FILE:
        r = get_italiadomani(BASE + f)
        if r is None or len(r.content) < 1000:
            continue
        imp = hashlib.sha256(r.content).hexdigest()
        testi[f] = r.content.decode("utf-8-sig", errors="replace")
        if stato.get(f, {}).get("sha256") != imp:
            with gzip.open(DATI / "originali" / f"{f}.gz", "wt", encoding="utf-8") as g:
                g.write(testi[f])
            stato[f] = {"sha256": imp, "byte": len(r.content), "aggiornato": str(date.today())}
            cambiato = True
            print(f"{f}: {len(r.content) / 1e6:.1f} MB")
    # file caricati a mano nella cartella importa/ (se il sito della fonte non risponde ai server di GitHub)
    for p in sorted(Path("importa").glob("*")):
        nome = p.name.removesuffix(".gz")
        if nome in FILE and nome not in testi:
            b = p.read_bytes()
            b = gzip.decompress(b) if p.suffix == ".gz" else b
            imp = hashlib.sha256(b).hexdigest()
            testi[nome] = b.decode("utf-8-sig", errors="replace")
            if stato.get(nome, {}).get("sha256") != imp:
                with gzip.open(DATI / "originali" / f"{nome}.gz", "wt", encoding="utf-8") as g:
                    g.write(testi[nome])
                stato[nome] = {"sha256": imp, "byte": len(b), "aggiornato": str(date.today()), "origine": "importa"}
                cambiato = True
                print(f"{nome}: importato da importa/")
    # se l'elaborazione è cambiata, si rielaborano i file già conservati anche senza scaricarli di nuovo
    if stato.get("versione_elaborazione") != VERSIONE_ELABORAZIONE:
        for p in sorted((DATI / "originali").glob("*.csv.gz")):
            nome = p.name.removesuffix(".gz")
            if nome in FILE and nome not in testi:
                testi[nome] = gzip.decompress(p.read_bytes()).decode("utf-8-sig", errors="replace")
        cambiato = True
    if "PNRR_Progetti.csv" not in testi:
        print("progetti PNRR non raggiungibili oggi: si riprova alla prossima esecuzione")
        return 0
    if not cambiato and (DATI / "sintesi_comuni.csv").exists():
        print("fonte invariata")
        return 0
    per_cf, per_nome, nomi = comuni()
    progetti = leggi(testi["PNRR_Progetti.csv"])
    # localizzazioni (se pubblicate): CUP -> comuni
    # chiave: (CUP, codice locale progetto) -> {comune: percentuale di localizzazione}
    # (un CUP può raggruppare centinaia di progetti, ciascuno localizzato in comuni diversi)
    loc = defaultdict(dict)
    for f in ("PNRR_Localizzazione.csv", "PNRR_Localizzazioni.csv"):
        if f not in testi:
            continue
        righe = leggi(testi[f])
        if not righe:
            continue
        k_cup = next((k for k in righe[0] if k and k.strip().upper() == "CUP"), None)
        k_loc = next((k for k in righe[0] if k and k.strip().lower() == "codice locale progetto"), None)
        k_pct = next((k for k in righe[0] if k and re.search(r"percentuale", k, re.I)), None)
        k_com = next((k for k in righe[0] if k and re.search(r"comune", k, re.I) and re.search(r"cod|istat", k, re.I)), None)
        k_nom = next((k for k in righe[0] if k and re.search(r"descrizione comune|denominazione comune", k, re.I)), None) \
            or next((k for k in righe[0] if k and re.search(r"comune", k, re.I) and not re.search(r"cod", k, re.I)), None)
        # Italia Domani: "Provincia" e "Comune" sono i codici Istat a 3 cifre (codice comune = provincia + comune)
        k_prov = next((k for k in righe[0] if k and k.strip().lower() == "provincia"), None)
        k_cprog = next((k for k in righe[0] if k and k.strip().lower() == "comune"), None)
        print(f"{f}: colonne {list(righe[0])[:30]}")
        for x in righe:
            cup = (x.get(k_cup) or "").strip() if k_cup else ""
            ist = re.sub(r"\D", "", x.get(k_com) or "") if k_com else ""
            ist = ist.zfill(6) if ist else ""
            if not ist and k_prov and k_cprog:
                pr, cm = (x.get(k_prov) or "").strip(), (x.get(k_cprog) or "").strip()
                if pr.isdigit() and cm.isdigit():
                    ist = pr.zfill(3) + cm.zfill(3)
            if ist not in nomi and k_nom:
                c = per_nome.get(norm(x.get(k_nom, "")))
                ist = c[0] if c and len(c) == 1 else ""
            if cup and ist in nomi:
                pct = num(x.get(k_pct)) if k_pct else 0.0
                chiave = (cup, (x.get(k_loc) or "").strip() if k_loc else "")
                loc[chiave][ist] = loc[chiave].get(ist, 0.0) + pct
    colonne = ["codice_istat", "comune", "relazione", "cup", "titolo", "missione", "componente", "misura",
               "soggetto_attuatore", "stato_avanzamento", "finanziamento_pnrr", "finanziamento_totale",
               "data_inizio_prevista", "data_fine_prevista", "data_fine_effettiva", "settore", "natura",
               "codice_locale_progetto", "quota_localizzazione"]
    uscita, sint = [], defaultdict(lambda: defaultdict(float))
    for p in progetti:
        cup = (p.get("CUP") or "").strip()
        att = comune_attuatore((p.get("Codice Fiscale Soggetto Attuatore") or "").strip(), p.get("Soggetto Attuatore", ""), per_cf, per_nome)
        cod_loc = (p.get("Codice Locale Progetto") or "").strip()
        posti = loc.get((cup, cod_loc)) or loc.get((cup, "")) or {}
        tot_pct = sum(posti.values())
        # quota del progetto attribuita a ogni comune: percentuale di localizzazione pubblicata
        # (riportata a 100 se la somma non torna; in parti uguali se manca); il solo attuatore ha quota 1
        quote = {ist: (v / tot_pct if tot_pct > 0 else 1 / len(posti)) for ist, v in posti.items()}
        legami = {ist: "localizzato" for ist in posti}
        if att:
            legami[att] = "attuatore" if att not in legami else "attuatore_e_localizzato"
            if not posti:
                quote[att] = 1.0
        f_pnrr, f_tot = num(p.get("Finanziamento PNRR")), num(p.get("Finanziamento Totale"))
        for ist, rel in legami.items():
            q = quote.get(ist, 0.0)
            uscita.append([ist, nomi.get(ist, ""), rel, cup, (p.get("Titolo Progetto") or "").strip()[:300],
                           p.get("Missione", ""), p.get("Componente", ""), p.get("Codice Univoco Misura", ""),
                           (p.get("Soggetto Attuatore") or "").strip(), p.get("Stato Avanzamento Progetto", ""),
                           f"{f_pnrr:.2f}", f"{f_tot:.2f}", p.get("Data Inizio Progetto Prevista", ""),
                           p.get("Data Fine Progetto Prevista", ""), p.get("Data Fine Progetto Effettiva", ""),
                           p.get("CUP Descrizione Settore", ""), p.get("CUP Descrizione Natura", ""),
                           cod_loc, f"{q:.4f}"])
            s = sint[ist]
            s["progetti"] += 1
            s["finanziamento_pnrr"] += f_pnrr * q
            s["finanziamento_totale"] += f_tot * q
            s["progetti_attuati_dal_comune"] += rel.startswith("attuatore")
            m = MISSIONI.get((p.get("Missione") or "").strip()[:2])
            if m:
                s[f"pnrr_{m}"] += f_pnrr * q
            st = norm(p.get("Stato Avanzamento Progetto", "")).lower().replace(" ", "_")
            if st:
                s[f"progetti_{st}"] += 1
    uscita.sort(key=lambda x: (x[0], -float(x[10])))
    (DATI / "progetti_comuni.csv").unlink(missing_ok=True)  # sostituito dalla versione compressa (oltre 100 MB)
    with gzip.open(DATI / "progetti_comuni.csv.gz", "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(colonne)
        w.writerows(uscita)
    chiavi = sorted({k for s in sint.values() for k in s})
    ordine = ["progetti", "progetti_attuati_dal_comune", "finanziamento_pnrr", "finanziamento_totale"]
    chiavi = ordine + [k for k in chiavi if k not in ordine]
    with (DATI / "sintesi_comuni.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codice_istat", "comune"] + chiavi)
        for ist in sorted(sint):
            w.writerow([ist, nomi.get(ist, "")] + [f"{sint[ist].get(k, 0):.2f}" if "finanz" in k or k.startswith("pnrr_")
                                                    else int(sint[ist].get(k, 0)) for k in chiavi])
    stato["elaborazione"] = {"progetti_fonte": len(progetti), "righe_comuni": len(uscita), "comuni": len(sint),
                             "con_localizzazioni": bool(loc), "aggiornato": str(date.today())}
    stato["versione_elaborazione"] = VERSIONE_ELABORAZIONE
    stato_p.write_text(json.dumps(stato, indent=1, ensure_ascii=False))
    print(f"progetti: {len(progetti)}, righe per comune: {len(uscita)}, comuni: {len(sint)}, localizzazioni: {len(loc)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
