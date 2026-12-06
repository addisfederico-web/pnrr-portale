import requests, re, io, zipfile
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}
def g(u):
    try:
        r=requests.get(u,headers=H,timeout=180); print("--",r.status_code,r.headers.get("content-type"),len(r.content),u,flush=True); return r
    except Exception as e: print("XX",u,str(e)[:150],flush=True)
r=g("https://www.istat.it/wp-content/uploads/2025/06/Bes_dei_territori_edizione_2025.zip")
if r is not None:
    z=zipfile.ZipFile(io.BytesIO(r.content))
    for n in z.namelist(): print("  Z",n,z.getinfo(n).file_size)
    for n in z.namelist():
        if n.lower().endswith((".csv",".txt")):
            print(z.read(n)[:800].decode("latin-1")); break
r=g("https://www.istat.it/notizia/matrici-di-contiguita-distanza-e-pendolarismo/")
if r is not None:
    for m in sorted(set(re.findall(r'href="([^"]+\.(?:zip|xlsx|csv))"',r.text))): print("  L",m)
r=g("https://www.istat.it/classificazione/principali-statistiche-geografiche-sui-comuni/")
if r is not None:
    for m in sorted(set(re.findall(r'href="([^"]+\.(?:zip|xlsx|xls|csv))"',r.text))): print("  G",m)
r=g("https://www.portaleacque.salute.gov.it/PortaleAcquePubblico/")
