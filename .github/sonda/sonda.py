import requests, re, io, zipfile
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}
def g(u,**k):
    try:
        r=requests.get(u,headers=H,timeout=120,**k); print("--",r.status_code,r.headers.get("content-type"),len(r.content),u); return r
    except Exception as e: print("XX",u,e)
for u in ["https://dati-ustat.mur.gov.it/dataset/3dd9ca7f-9cc9-4a1a-915c-e569b181dbd5/resource/32d26e28-a0b5-45f3-9152-6072164f3e63/download/02_iscrittixateneo.csv",
          "https://dati-ustat.mur.gov.it/dataset/a60a221d-1c0d-4abb-bc8b-2199f61c205d/resource/794d10f3-0fdf-42ad-9f0b-2f7489ec6ef6/download/cod_atenei.csv",
          "https://dati-ustat.mur.gov.it/dataset/a60a221d-1c0d-4abb-bc8b-2199f61c205d/resource/6d2c8ec0-27c2-4166-8ac7-696acff1549f/download/bdg_provenienza_iscritti_serie-triennale.csv"]:
    r=g(u)
    if r is not None: print(r.content[:600].decode("utf-8","replace"))
r=g("https://dati-ustat.mur.gov.it/api/3/action/package_search?q=sedi%20corsi&rows=8")
try:
    for p in r.json()["result"]["results"]:
        print(" P",p["name"]); [print("    ",x.get("name"),x.get("url")) for x in p["resources"][:6]]
except Exception as e: print(e)
r=g("https://ucs.interno.gov.it/ucs/contenuti/Sfratti-0000000.htm")
r=g("https://ucs.interno.gov.it/ucs/allegati/Download:Provvedimenti_esecutivi_di_sfratto_e_richieste_di_esecuzione_dati_2023-20638488.htm")
if r is not None:
    print(r.content[:300])
    for m in re.findall(r'href="([^"]+)"', r.text)[:60]: print("   L",m)
r=g("https://ucs.interno.gov.it/ucs/")
if r is not None:
    for m in set(re.findall(r'href="([^"]*(?:sfratt|Sfratt)[^"]*)"', r.text)): print("   S",m)
r=g("https://www.istat.it/wp-content/uploads/2025/06/Bes_dei_territori_edizione_2025.zip")
if r is not None and r.content[:2]==b"PK":
    z=zipfile.ZipFile(io.BytesIO(r.content)); print(z.namelist()[:40])
