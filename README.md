# pnrr-portale

Progetti del PNRR (Piano Nazionale di Ripresa e Resilienza) per comune, aggiornati in automatico ogni settimana da GitHub Actions.

Per chi compra, affitta o investe: mostra quanti fondi arrivano sul territorio e per cosa (scuole, asili, rigenerazione urbana, mobilità, sanità, digitalizzazione), lo stato dei cantieri e le date di fine prevista.

## File

| File | Contenuto |
|---|---|
| `dati/sintesi_comuni.csv` | Per comune: numero di progetti, finanziamento PNRR e totale (euro), ripartizione per missione, progetti per stato di avanzamento. Gli importi dei progetti localizzati in più comuni sono ripartiti secondo la percentuale di localizzazione pubblicata da Italia Domani |
| `dati/progetti_comuni.csv.gz` | Elenco dei progetti per comune (compresso): CUP, codice locale del progetto, titolo, missione, soggetto attuatore, stato, importi, date previste ed effettive, quota di localizzazione nel comune |
| `dati/originali/*.csv.gz` | File open data della fonte, invariati e compressi |
| `dati/stato.json` | Impronta e data dei file scaricati |

La colonna `relazione` indica il legame con il comune: `attuatore` (il progetto è realizzato dal comune), `localizzato` (il progetto ricade nel comune, se la fonte pubblica le localizzazioni) o entrambi.
Il comune attuatore è riconosciuto dal codice fiscale (anagrafica SIOPE) o, in mancanza, dalla denominazione "Comune di ...".

## Aggiornamento

Il sito di Italia Domani rifiuta le richieste che arrivano dai server di GitHub: in quel caso lo script scarica i file tramite un proxy pubblico italiano (elenchi aggiornati di proxifly e proxyscrape; il collegamento resta HTTPS con verifica del certificato, quindi il proxy non può leggere né modificare i dati). Se nessun proxy funziona l'esecuzione termina senza errori e riprova la settimana successiva. In alternativa si può scaricare `PNRR_Progetti.csv` dal catalogo open data di Italia Domani e caricarlo nella cartella `importa/`: il workflow parte da solo e rielabora i dati.


Workflow `pnrr.yml`, ogni lunedì (o a mano da Actions → *Run workflow*). I file vengono rielaborati solo se la fonte è cambiata.

Fonte: Italia Domani - Presidenza del Consiglio dei Ministri, sistema ReGiS. Licenza CC BY 4.0.
