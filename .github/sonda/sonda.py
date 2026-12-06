import requests, re
r=requests.get("https://esploradati.istat.it/SDMXWS/rest/dataflow/IT1/all/latest",timeout=300,headers={"User-Agent":"Mozilla/5.0 dati-comuni/1.0"})
print(r.status_code,len(r.text))
for m in re.finditer(r'<structure:Dataflow [^>]*id="([^"]+)"[^>]*>(.*?)</structure:Dataflow>',r.text,re.S):
    nomi=re.findall(r'<common:Name xml:lang="it">([^<]+)',m.group(2))
    n=" | ".join(nomi)
    if m.group(1).startswith(("47_850","165_1245","111_111")):
        print(m.group(1),"::",n[:150])
for f in ["165_1245_DF_DCIS_PREVCOM_4","165_1245_DF_DCIS_PREVCOM_1","111_111_DF_DCSC_PERM_RAP1_1"]:
    t=requests.get(f"https://esploradati.istat.it/SDMXWS/rest/dataflow/IT1/{f}/latest?references=datastructure",timeout=300).text
    print(f, re.findall(r'<structure:Dimension id="([^"]+)"',t))
