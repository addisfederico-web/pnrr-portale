import requests, re
r=requests.get("https://esploradati.istat.it/SDMXWS/rest/dataflow/IT1/all/latest",timeout=300,headers={"User-Agent":"Mozilla/5.0 dati-comuni/1.0"})
print(r.status_code,len(r.text))
for m in re.finditer(r'<structure:Dataflow [^>]*id="([^"]+)"[^>]*>(.*?)</structure:Dataflow>',r.text,re.S):
    nomi=re.findall(r'<common:Name xml:lang="it">([^<]+)',m.group(2))
    n=" | ".join(nomi)
    if re.search(r"infanzia|nidi|asili|previsio|tasso di occupazione|tasso di disoccupazione|PERM_RAP|socio.educativ",n,re.I):
        print(m.group(1),"::",n[:150])
