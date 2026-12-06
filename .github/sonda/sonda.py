import requests, json
H={"User-Agent":"Mozilla/5.0 dati-comuni/1.0"}
for q in ['mobile','5G','4G','copertura','radiomobile','LTE']:
    rr=requests.get("https://geo.agcom.it/arcgis/sharing/rest/search",params={"q":q,"f":"json","num":40},headers=H,timeout=60)
    try: r=rr.json()
    except Exception: print("NONJSON",rr.status_code,rr.text[:300]); continue
    print("==",q,r.get("total"))
    for it in r.get("results",[])[:40]:
        print("  ",it.get("type"),"|",it.get("title")[:100],"|",it.get("id"),"|",it.get("modified"))
for u in ["https://discodata.eea.europa.eu/sql?query=SELECT%20TOP%201%20*%20FROM%20%5BNoise%5D.%5Blatest%5D.%5BDF4_8_DataLog%5D&p=1&nrOfHits=1",
          "https://noise.discomap.eea.europa.eu/arcgis/rest/services?f=json",
          "https://sdi.eea.europa.eu/catalogue/srv/api/search/records/_search"]:
    try:
        r=requests.get(u,headers=H,timeout=60); print("--",r.status_code,u); print(r.text[:1500])
    except Exception as e: print("XX",u,e)
