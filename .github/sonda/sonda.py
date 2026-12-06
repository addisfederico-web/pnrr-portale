import requests
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}
for u in ["https://www.italiadomani.gov.it/content/dam/sogei-ng/opendata/PNRR_Progetti.csv",
          "https://www.siope.it/documenti/siope2/open/last/SIOPE_ANAGRAFICHE.zip",
          "https://www.siope.it/Siope/documenti/siope2/open/last/SIOPE_ANAGRAFICHE.zip",
          "https://bdap-opendata.rgs.mef.gov.it/SpodCkanApi/api/3/datastore/dump/c76e90f7-eea5-4f32-8767-6b60e3505a1d.csv",
          "https://bdap-opendata.rgs.mef.gov.it/SpodCkanApi/api/3/action/package_search?q=capacita%20fiscale&rows=10",
          "https://bdap-opendata.rgs.mef.gov.it/SpodCkanApi/api/3/action/package_search?q=PNRR&rows=10"]:
    try:
        r=requests.get(u,headers={**UA,"Range":"bytes=0-3000"},timeout=90,allow_redirects=True)
        print("--",r.status_code,r.headers.get("content-type"),r.headers.get("content-range"),u); print(r.content[:1500].decode("latin-1","replace").replace("\n"," | ")[:1500])
    except Exception as e: print("XX",u,e)
