# Documento di Analisi dei Requisiti — Weather Aggregator
**Iterazione 0 (Envisioning) — Processo AMDD**

- **Team:** Algeri Nicola (1092461), Bertoli Marco (1092563), Fiorentini Davide (1091979), Magli Federico (1093980)
- **Artefatti collegati:**
  - Diagramma dei casi d'uso: `docs/iteration-0/requirements/use_case_diagram.puml`
  - Diagramma dei componenti: `docs/iteration-0/architecture/component_diagram.puml`
  - [Roadmap dei requisiti per le iterazioni e ADM](https://docs.google.com/spreadsheets/d/10ADHtKi5Zg1J3i9NpSl39cSRpWYiTWRaKsadT5ev3OQ/edit?usp=sharing)

---

## 1. Stakeholder e Attori
In coerenza con il diagramma dei casi d'uso (`use_case_diagram.puml`), il sistema interagisce con i seguenti attori:
- **Utente (Primario):** consulta le previsioni meteorologiche aggregate, confronta le diverse fonti, verifica la concordanza e l'affidabilità storica tramite interfaccia web.
- **Amministratore (Primario):** configura e gestisce le fonti meteorologiche esterne e i parametri statistici del motore di analisi tramite pannello Django Admin.
- **Applicazione client esterna (Primario):** sistema di terze parti che accede ai dati aggregati tramite API REST/JSON autenticate.
- **Scheduler / Tempo (Primario):** processo pianificato che avvia periodicamente la raccolta dei dati storici/osservati e il ricalcolo dei pesi di affidabilità delle fonti.
- **Servizio di geocoding (Secondario):** servizio esterno interrogato per convertire il nome di una località in coordinate geografiche (latitudine/longitudine).
- **Servizio meteo esterno (Secondario):** provider meteorologici pubblici interrogati tramite API REST per ottenere le serie previsionali e i dati osservati.

---

## 2. Requisiti Funzionali e User Story (`R-01` – `R-12`)

### Riepilogo e pianificazione sulle iterazioni
| ID | Titolo breve | Caso d'uso | Priorità | Iterazione target |
| :--- | :--- | :--- | :--- | :--- |
| **R-01** | Ricerca località e geocoding | `UC1` | Must | Iterazione 1 |
| **R-02** | Previsione aggregata su variabile e intervallo temporale | `UC2`, `Acquisire e normalizzare` | Must | Iterazione 1 |
| **R-03** | Confronto tabellare e grafico tra le singole fonti | `UC3` | Must | Iterazione 1 |
| **R-04** | Indice di concordanza e rilevamento previsioni anomale | `UC4` | Must | Iterazione 1 |
| **R-05** | Caching delle risposte API e fallback su errori/timeout | `Acquisire e normalizzare` | Should | Iterazione 1 |
| **R-06** | Gestione e configurazione delle fonti meteorologiche | `UC8` | Should | Iterazione 2 (intermedia) |
| **R-07** | Configurazione dei parametri del motore di analisi | `UC9` | Should | Iterazione 2 (intermedia) |
| **R-08** | Esposizione della previsione aggregata tramite API REST | `UC6` | Should | Iterazione 2 (intermedia) |
| **R-09** | Autenticazione e gestione credenziali per client API esterni | `UC7` | Should | Iterazione 2 (intermedia) |
| **R-10** | Raccolta periodica di previsioni e dati osservati tramite scheduler | `UC10`, `Acquisire e normalizzare` | Could | Iterazione 3 (finale) |
| **R-11** | Calcolo metriche di errore storico e aggiornamento pesi | `UC11` | Could | Iterazione 3 (finale) |
| **R-12** | Consultazione dell'affidabilità storica delle fonti | `UC5` | Could | Iterazione 3 (finale) |

---

### Dettaglio delle User Story

#### `R-01` — Ricerca località e geocoding (`UC1`)
- **User Story:** Come **utente**, voglio **cercare una località inserendone il nome e selezionarla tra gli eventuali risultati restituiti**, in modo da **ottenere le coordinate geografiche esatte per richiedere le previsioni meteo**.
- **Criteri di accettazione:**
  - Inserendo una stringa valida (es. *"Bergamo"*), il sistema interroga il servizio di geocoding e mostra i risultati disambiguati (nome, regione/paese, latitudine, longitudine) salvando la selezione.
  - In caso di stringa vuota o località inesistente, mostra un messaggio chiaro senza sollevare errori interni.

#### `R-02` — Previsione aggregata su variabile e intervallo temporale (`UC2`, `Acquisire e normalizzare le previsioni`)
- **User Story:** Come **utente**, voglio **selezionare una variabile meteorologica e un intervallo temporale per la località scelta**, in modo da **consultare una previsione aggregata unica (media, mediana, minimo, massimo e media pesata)**.
- **Criteri di accettazione:**
  - Data una località valida e almeno due fonti attive, il sistema normalizza unità e fusi orari e allinea le serie sulla griglia temporale comune.
  - Il sistema gestisce le variabili temperatura (°C), precipitazioni (mm) e velocità del vento (km/h); l'utente può selezionare un intervallo temporale compreso nelle prossime 72 ore, a passo orario.
  - Per ogni istante dell'intervallo selezionato il sistema calcola correttamente media, mediana, minimo, massimo e media pesata (con pesi uniformi in assenza di storico).

#### `R-03` — Confronto tabellare e grafico tra le singole fonti (`UC3`)
- **User Story:** Come **utente**, voglio **confrontare fianco a fianco le previsioni normalizzate delle singole fonti in formato tabellare e grafico sull'intervallo temporale selezionato**, in modo da **osservare le differenze tra i vari modelli meteorologici**.
- **Criteri di accettazione:**
  - La pagina dei risultati mostra per ogni timestamp della griglia comune i valori normalizzati con la stessa unità di misura per ciascuna fonte disponibile, sia in tabella sia in un grafico temporale interattivo (Chart.js).
  - Vengono indicate chiaramente le fonti attive e le relative attribuzioni richieste dalle licenze d'uso (`V-02`).

#### `R-04` — Indice di concordanza e rilevamento previsioni anomale (`UC4`)
- **User Story:** Come **utente**, voglio **visualizzare un indice quantitativo di concordanza tra le fonti e l'evidenziazione delle previsioni anomale (outlier)**, in modo da **valutare l'affidabilità della previsione prima di pianificare un'attività all'aperto**.
- **Criteri di accettazione:**
  - Il `Motore di analisi` calcola la dispersione (deviazione standard), un indice di concordanza normalizzato (es. in $[0, 1]$ o $[0\%, 100\%]$) e identifica le fonti che superano la soglia di anomalia configurata.
  - L'interfaccia web evidenzia visivamente gli istanti con bassa concordanza e le fonti anomale.

#### `R-05` — Caching delle risposte API e fallback su errori/timeout (`Acquisire e normalizzare le previsioni`)
- **User Story:** Come **sistema (layer di acquisizione e cache)**, voglio **memorizzare temporaneamente in cache le risposte delle API meteo e di geocoding ed eseguire fallback sulle fonti residue in caso di errore di una sorgente**, in modo da **garantire continuità del servizio e rispettare i limiti di utilizzo delle API gratuite**.
- **Criteri di accettazione:**
  - Una seconda richiesta per la stessa località e finestra temporale entro il TTL configurato legge i dati da `ICache` senza effettuare chiamate HTTP esterne.
  - Se una fonte esterna restituisce errore HTTP o timeout, il sistema la esclude dal calcolo corrente completando l'elaborazione con le fonti residue e segnalando un avviso all'utente.

#### `R-06` — Gestione e configurazione delle fonti meteorologiche (`UC8`)
- **User Story:** Come **amministratore**, voglio **abilitare, disabilitare e configurare le fonti meteorologiche esterne dal pannello di amministrazione Django**, in modo da **gestire gli adattatori attivi senza modificare il codice sorgente**.
- **Criteri di accettazione:**
  - Tramite Django Admin (`gestione`), l'amministratore può attivare o disattivare una fonte configurata, impostarne endpoint base, timeout, peso iniziale e attribuzione.
  - Le modifiche hanno effetto immediato sulle richieste successive tramite l'interfaccia `IConfigurazione`.

#### `R-07` — Configurazione dei parametri del motore di analisi (`UC9`)
- **User Story:** Come **amministratore**, voglio **configurare i parametri del motore di analisi (passo della griglia temporale, soglia di rilevamento anomalie, metodo di aggregazione predefinito, TTL cache)**, in modo da **calibrare il comportamento statistico del sistema**.
- **Criteri di accettazione:**
  - L'amministratore modifica i parametri da Django Admin con validazione dei range ammessi (es. soglia $> 0$, passo griglia valido).
  - Il `Motore di analisi` legge i valori aggiornati tramite `IConfigurazione` e li applica alle elaborazioni successive senza richiedere il riavvio dell'applicazione.

#### `R-08` — Esposizione della previsione aggregata tramite API REST (`UC6`)
- **User Story:** Come **applicazione client esterna**, voglio **interrogare un endpoint REST/JSON per ottenere la previsione aggregata, l'indice di concordanza e le anomalie di una località**, in modo da **integrare i dati elaborati in servizi terzi**.
- **Criteri di accettazione:**
  - Una richiesta `GET` valida verso `IPrevisioniPubbliche` (con località/coordinate, variabile e intervallo) restituisce HTTP `200 OK` con payload JSON strutturato e documentato.
  - Richieste con parametri mancanti o non validi restituiscono HTTP `400 Bad Request` con dettaglio strutturato dell'errore.

#### `R-09` — Autenticazione e gestione credenziali per client API esterni (`UC7`)
- **User Story:** Come **applicazione client esterna** (o amministratore per suo conto), voglio **autenticarmi tramite API key dedicata e gestire le credenziali di accesso alle API pubbliche**, in modo da **proteggere il servizio da abusi e tracciare gli accessi**.
- **Criteri di accettazione:**
  - È possibile generare, ruotare e revocare API key associabili a client esterni tramite il componente `gestione`.
  - Le chiamate all'endpoint REST prive di chiave o con chiave revocata/scaduta ricevono HTTP `401 Unauthorized` o `403 Forbidden` e non accedono al motore di analisi.

#### `R-10` — Raccolta periodica di previsioni e dati osservati tramite scheduler (`UC10`, `Acquisire e normalizzare le previsioni`)
- **User Story:** Come **scheduler automatico**, voglio **raccogliere e archiviare periodicamente le previsioni emesse dalle fonti e i corrispondenti dati meteorologici osservati per le località monitorate**, in modo da **costruire uno storico confrontabile**.
- **Criteri di accettazione:**
  - L'esecuzione del comando/task schedulato acquisisce previsioni e osservazioni reali normalizzate e le salva nel database relazionale tramite `storico` e `IPersistenza` associate a località, fonte, timestamp di emissione e timestamp di validità.
  - L'operazione è idempotente (non duplica record identici per lo stesso slot già archiviato).

#### `R-11` — Calcolo metriche di errore storico e aggiornamento pesi (`UC11`)
- **User Story:** Come **scheduler automatico**, voglio **ricalcolare periodicamente le metriche di errore storico (es. MAE, RMSE) confrontando previsioni passate e dati osservati e aggiornare automaticamente i pesi di affidabilità delle fonti**, in modo da **migliorare l'aggregazione pesata**.
- **Criteri di accettazione:**
  - Dato un insieme storico di coppie `(previsione, osservazione)`, il sistema calcola MAE/RMSE per fonte, località e variabile e aggiorna i pesi normalizzati ($\sum w_i = 1$, peso maggiore alle fonti con errore minore).
  - In assenza di storico (*cold start*), il sistema ricade su pesi uniformi o configurati manualmente.

#### `R-12` — Consultazione dell'affidabilità storica delle fonti (`UC5`)
- **User Story:** Come **utente**, voglio **consultare una vista dedicata all'affidabilità storica delle fonti (metriche di errore MAE/RMSE e pesi correnti) per la località e la variabile selezionate**, in modo da **sapere quali servizi si sono dimostrati più precisi nel tempo**.
- **Criteri di accettazione:**
  - L'interfaccia web visualizza per la località selezionata la classifica delle fonti con relative metriche di errore storico (MAE, RMSE), numero di campioni valutati e peso attuale.
  - In assenza di storico mostra un avviso informativo chiaro.

---

## 3. Scenari Principali (Flussi di Esecuzione)

### Scenario S-01: Ricerca località e selezione (`R-01`)
1. L'utente accede all'interfaccia web (`Client web`) e inserisce il nome di una località nella barra di ricerca.
2. `Servizio previsioni` interroga `Localizzazione` (`ILocalita`), che verifica `ICache` ed eventualmente chiama il `Servizio di geocoding` (`API REST geocoding`).
3. Il sistema restituisce una o più località corrispondenti con coordinate geografiche; l'utente seleziona la località desiderata.

### Scenario S-02: Consultazione previsione aggregata, confronto e concordanza (`R-02` → `R-05`)
1. Per la località selezionata, l'utente sceglie variabile meteorologica e orizzonte temporale (`R-02`).
2. `Servizio previsioni` verifica tramite `ICache` se esiste una risposta valida in cache (`R-05`); in caso di *cache miss*, invoca `Acquisizione` (`IAcquisizione`), che interroga gli adattatori delle fonti attive (`Adattatore fonte 1..n`).
3. `Acquisizione` invia i dati grezzi a `Normalizzazione` (`INormalizzazione`), che uniforma unità di misura, fusi orari e allinea le serie sulla griglia temporale comune.
4. `Servizio previsioni` passa le serie normalizzate al `Motore di analisi` (`IAnalisi`), che calcola statistiche aggregate, pesi, indice di concordanza e anomalie.
5. L'app Django `web` renderizza la pagina con la sintesi aggregata (`R-02`), la tabella/grafico di confronto tra le fonti (`R-03`) e l'indicatore di concordanza con eventuali alert sulle anomalie (`R-04`).

### Scenario S-03: Interrogazione API REST esterna (`R-08`, `R-09`)
1. Un'`Applicazione client esterna` invia una richiesta HTTP `GET` verso `IPrevisioniPubbliche` includendo la propria API key nell'header dedicato.
2. Il componente `api` valida la credenziale tramite `IAutenticazione` (`gestione`, `R-09`).
3. Se la chiave è valida, `api` invoca `Servizio previsioni` (`IPrevisioni`) e restituisce al client il payload JSON con previsione aggregata, concordanza e anomalie (`R-08`).

**Flusso alternativo (località indicata per nome):** `api` cerca le località candidate tramite `IPrevisioni` e restituisce un risultato per ciascuna, entro il `limite` richiesto. Se nessuna località corrisponde, risponde `404`. Il formato è descritto in [`api.md`](../../iteration-2/api.md).

### Scenario S-04: Raccolta periodica e aggiornamento storico dell'affidabilità (`R-10`, `R-11`)
1. Lo `Scheduler` attiva il job periodico di archiviazione (`R-10`).
2. Il componente `storico` acquisisce le previsioni correnti e i dati osservati relativi agli intervalli trascorsi, salvandoli nel database tramite `IPersistenza`.
3. Lo `Scheduler` attiva il ricalcolo dell'accuratezza (`R-11`): `storico` confronta previsioni passate e osservazioni reali, calcola MAE/RMSE per fonte e aggiorna i pesi utilizzati nelle successive aggregazioni e mostrati all'utente (`R-12`).

---

## 4. Requisiti Non Funzionali e Vincoli (`NF-01` – `NF-04`, `V-01` – `V-06`)

### 4.1 Requisiti non funzionali verificabili (tracciati in roadmap)
- **`NF-01` (Prestazioni e tempi di risposta — Iterazione 1, rif. `ADR-001`, `ADR-003`):**
  - Il sistema deve elaborare e restituire una previsione aggregata entro **500 ms** quando i dati sono presenti in cache ed entro **5 secondi** in caso di interrogazione delle API meteorologiche esterne, applicando un timeout massimo di **3 secondi** per singolo adattatore.
  - *Criterio di accettazione:* su 20 richieste ripetute per la stessa località entro il TTL della cache, il tempo medio di risposta lato server è $\le 500\text{ ms}$; con API esterne simulate o reali il tempo totale non supera i $5\text{ s}$ e un singolo adattatore lento oltre $3\text{ s}$ viene interrotto senza bloccare la risposta.
- **`NF-02` (Sicurezza delle credenziali e protezione degli endpoint — Iterazione 2, rif. `ADR-001`, `ADR-003`):**
  - Le API key delle fonti esterne non devono mai essere versionate nel repository né esposte nei log o nelle risposte HTTP; le API key dei client esterni devono essere memorizzate nel database esclusivamente come hash crittografico e trasmesse tramite header HTTP dedicato (es. `X-API-Key`).
  - *Criterio di accettazione:* le variabili sensibili sono gestite tramite file `.env` escluso da Git (`.env.example` fornito); le API key dei client esterni sono salvate nel DB solo tramite hash (es. SHA-256/PBKDF2) e nessun segreto compare nei log applicativi o nei payload JSON di errore.
- **`NF-03` (Portabilità e riproducibilità dell'ambiente — Iterazione 1, rif. `ADR-001`, `ADR-002`, `ADR-003`):**
  - Il sistema deve poter essere avviato e verificato su qualsiasi macchina dotata di Docker e Docker Compose con un singolo comando, senza richiedere installazioni manuali di Python o PostgreSQL sull'host.
  - *Criterio di accettazione:* eseguendo `docker compose up --build` su un clone pulito del repository, i container `app`, `scheduler` e `db` si avviano correttamente, applicano le migrazioni e rendono accessibile l'applicazione web.
- **`NF-04` (Qualità del codice, complessità algoritmica e copertura test — Iterazione 1, rif. `ADR-001`, `ADR-002`):**
  - Il package di dominio (`Localizzazione`, `Acquisizione`, `Normalizzazione`, `Motore di analisi`, `Servizio previsioni`) deve raggiungere una copertura dei test unitari almeno dell'**80%** e mantenere una complessità ciclomatica media di grado A/B ($\le 10$ per funzione) verificata con `Radon` e `Ruff`.
  - *Criterio di accettazione:* a chiusura di ogni iterazione a partire dall'Iterazione 1, `pytest --cov` attesta $\ge 80\%$ di *line coverage* sui moduli di dominio, `ruff check .` restituisce 0 errori e `radon cc` non segnala funzioni con complessità $\ge C$ senza giustificazione; i report sono salvati in `/reports`.

### 4.2 Proprietà architetturali e vincoli di processo (`V-01` – `V-06`)
- **`RNF-01` (Disaccoppiamento architetturale — `V-04`, `ADR-001`):** i moduli di dominio (`Localizzazione`, `Acquisizione`, `Normalizzazione`, `Motore di analisi`, `Servizio previsioni`) devono essere implementati in Python puro senza dipendenze dirette dal framework Django, comunicando con l'infrastruttura tramite interfacce dedicate (`ICache`, `IConfigurazione`).
- **`RNF-02` (Estensibilità delle fonti — `ADR-001`):** l'aggiunta di un nuovo provider meteorologico deve richiedere esclusivamente l'implementazione di un nuovo adattatore che estenda `AdattatoreMeteo` (ADR-004) e la sua registrazione in configurazione, senza modificare `Normalizzazione` o `Motore di analisi`.
- **`RNF-03` (Resilienza e gestione rate-limit — `V-02`, `R-05`):** il sistema deve utilizzare il meccanismo di caching (`ICache`) per evitare chiamate ripetute verso le API pubbliche gratuite e deve continuare a fornire risultati anche in caso di indisponibilità temporanea di una singola fonte esterna.
- **Vincoli di processo e architettura (`V-01` – `V-06`):** sviluppo incrementale AMDD su 4 iterazioni documentate (`V-01`), utilizzo esclusivo di API meteo pubbliche gratuite con relative attribuzioni (`V-02`), diagrammi UML versionati in PlantUML `.puml` + immagini (`V-03`), stack Python 3.12+ / Django disaccoppiato (`V-04`, `ADR-001`), tool chain completa (`V-05`, `ADR-002`) e architettura a runtime distribuita tramite Docker Compose su container `app`, `scheduler` e `db` (`V-06`, `ADR-003`).
