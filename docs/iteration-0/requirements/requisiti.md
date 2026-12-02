# Documento di Analisi dei Requisiti — Weather Aggregator
**Iterazione 0 (Envisioning) — Processo AMDD**

* **Team:** Algeri Nicola (1092461), Bertoli Marco (1092563)
* **Artefatti collegati:**
  * Diagramma dei casi d'uso: `docs/iteration-0/requirements/use_case_diagram.puml`
  * Diagramma dei componenti: `docs/iteration-0/architecture/component_diagram.puml`
  * [Roadmap dei requisiti per le iterazioni e ADM](https://docs.google.com/spreadsheets/d/10ADHtKi5Zg1J3i9NpSl39cSRpWYiTWRaKsadT5ev3OQ/edit?usp=sharing)**


---

## 1. Stakeholder e Attori
In coerenza con il diagramma dei casi d'uso (`use_case_diagram.puml`), il sistema interagisce con i seguenti attori:
* **Utente (Primario):** consulta le previsioni meteorologiche aggregate, confronta le diverse fonti, verifica la concordanza e l'affidabilità storica tramite interfaccia web.
* **Amministratore (Primario):** configura e gestisce le fonti meteorologiche esterne e i parametri statistici del motore di analisi tramite pannello Django Admin.
* **Applicazione client esterna (Primario):** sistema di terze parti che accede ai dati aggregati tramite API REST/JSON autenticate.
* **Scheduler / Tempo (Primario):** processo pianificato che avvia periodicamente la raccolta dei dati storici/osservati e il ricalcolo dei pesi di affidabilità delle fonti.
* **Servizio di geocoding (Secondario):** servizio esterno interrogato per convertire il nome di una località in coordinate geografiche (latitudine/longitudine).
* **Servizio meteo esterno (Secondario):** provider meteorologici pubblici interrogati tramite API REST per ottenere le serie previsionali e i dati osservati.

---

## 2. Requisiti Funzionali e User Story (`R-01` – `R-12`)

### Riepilogo e pianificazione sulle iterazioni
| ID | Titolo breve | Caso d'uso | Priorità | Iterazione target |
| :--- | :--- | :--- | :--- | :--- |
| **R-01** | Ricerca località e geocoding | `UC1` | Must | Iterazione 1 |
| **R-02** | Selezione variabile meteorologica e orizzonte temporale | `UC2` | Must | Iterazione 1 |
| **R-03** | Acquisizione multi-fonte e normalizzazione su griglia comune | `Acquisire e normalizzare` | Must | Iterazione 1 |
| **R-04** | Consultazione della previsione meteorologica aggregata | `UC2` | Must | Iterazione 1 |
| **R-05** | Confronto tra le previsioni delle singole fonti | `UC3` | Must | Iterazione 1 |
| **R-06** | Visualizzazione indice di concordanza e previsioni anomale | `UC4` | Must | Iterazione 1 |
| **R-07** | Gestione e configurazione delle fonti meteorologiche | `UC8` | Should | Iterazione 2 |
| **R-08** | Configurazione dei parametri del motore di analisi | `UC9` | Should | Iterazione 2 |
| **R-09** | Esposizione della previsione aggregata tramite API REST | `UC6` | Should | Iterazione 2 |
| **R-10** | Autenticazione e gestione credenziali per client API esterni | `UC7` | Should | Iterazione 2 |
| **R-11** | Raccolta periodica di previsioni e dati osservati tramite scheduler | `UC10` | Could | Iterazione 3 |
| **R-12** | Calcolo accuratezza storica, aggiornamento pesi e consultazione | `UC11`, `UC5` | Could | Iterazione 3 |

---

### Dettaglio delle User Story

#### `R-01` — Ricerca località e geocoding (`UC1`)
* **User Story:** Come **utente**, voglio **cercare una località inserendone il nome** (e disambiguare eventuali risultati omonimi), in modo da **ottenere le coordinate geografiche esatte per cui richiedere le previsioni meteo**.
* **Criteri di accettazione:**
  * Inserendo una stringa valida (es. *"Bergamo"*), il sistema interroga il servizio di geocoding e restituisce l'elenco delle località corrispondenti con nome, paese/regione, latitudine e longitudine.
  * In caso di risultati multipli omonimi, l'utente può selezionare la località desiderata.
  * In caso di località inesistente o input vuoto, il sistema mostra un messaggio di errore chiaro senza sollevare eccezioni non gestite.

#### `R-02` — Selezione variabile meteorologica e orizzonte temporale (`UC2`)
* **User Story:** Come **utente**, voglio **selezionare la variabile meteorologica di interesse (es. temperatura, precipitazioni, velocità del vento) e l'intervallo temporale**, in modo da **focalizzare l'analisi sulle condizioni rilevanti per l'attività pianificata**.
* **Criteri di accettazione:**
  * L'interfaccia web consente di scegliere tra almeno 3 variabili meteorologiche principali (temperatura in °C, precipitazioni in mm, vento in km/h) e un orizzonte temporale (es. 24h, 48h, 72h).
  * La selezione aggiorna i dati mostrati per la località corrente mantenendo coerenza tra tabelle e grafici.

#### `R-03` — Acquisizione multi-fonte e normalizzazione su griglia comune (`Acquisire e normalizzare le previsioni`)
* **User Story:** Come **utente** (tramite il sistema), voglio **che le previsioni provenienti da fonti esterne con formati, unità di misura e passi temporali diversi vengano convertite e allineate automaticamente su una griglia temporale comune**, in modo da **rendere i dati confrontabili e aggregabili senza distorsioni**.
* **Criteri di accettazione:**
  * Ogni fonte esterna è incapsulata in un adattatore dedicato conforme all'interfaccia `IAcquisizione` (`Adattatore fonte 1..n`).
  * Le unità di misura vengono convertite in uno standard uniforme (es. °C, mm, km/h) e i timestamp vengono allineati al fuso orario della località (o UTC) sulla griglia temporale configurata.
  * Se una fonte restituisce errore o timeout, il sistema segnala il degrado parziale e completa l'elaborazione con le fonti disponibili (almeno 2 fonti attive).

#### `R-04` — Consultazione della previsione meteorologica aggregata (`UC2`)
* **User Story:** Come **utente**, voglio **consultare la previsione meteorologica aggregata (media, mediana, minimo, massimo e aggregazione pesata) per ciascun istante della griglia temporale**, in modo da **avere una sintesi unica e immediata senza dover confrontare manualmente più siti**.
* **Criteri di accettazione:**
  * Per ogni slot temporale dell'intervallo richiesto, il motore di analisi calcola e visualizza media, mediana, valore minimo, valore massimo e valore aggregato pesato.
  * I risultati sono consultabili sia in forma tabellare sia tramite grafico temporale interattivo.

#### `R-05` — Confronto tra le previsioni delle singole fonti (`UC3`)
* **User Story:** Come **utente**, voglio **confrontare fianco a fianco le serie previsionali normalizzate delle singole fonti insieme alla serie aggregata**, in modo da **osservare in dettaglio come ciascun modello meteorologico prevede l'evoluzione del tempo**.
* **Criteri di accettazione:**
  * La vista di confronto mostra per ogni fonte attiva i valori allineati sugli stessi istanti temporali.
  * Il grafico multi-serie sovrappone le curve delle singole fonti alla curva aggregata con legenda chiara.

#### `R-06` — Visualizzazione indice di concordanza e previsioni anomale (`UC4`)
* **User Story:** Come **utente**, voglio **visualizzare un indice quantitativo di concordanza tra le fonti e l'evidenziazione automatica delle previsioni anomale (outlier)**, in modo da **valutare l'affidabilità della previsione complessiva ed individuare eventuali servizi fuori scala**.
* **Criteri di accettazione:**
  * Il motore di analisi calcola per ciascuno slot temporale (e in sintesi sull'intervallo) un indice di concordanza normalizzato (es. in $[0, 1]$ o $[0\%, 100\%]$) basato sulla dispersione tra le fonti.
  * Le previsioni che superano la soglia di deviazione configurata rispetto al consenso vengono contrassegnate visivamente come anomale.

#### `R-07` — Gestione e configurazione delle fonti meteorologiche (`UC8`)
* **User Story:** Come **amministratore**, voglio **abilitare, disabilitare e configurare le fonti meteorologiche esterne (endpoint, API key, stato attivo) tramite pannello di amministrazione**, in modo da **gestire gli adattatori attivi senza dover modificare o ridistribuire il codice**.
* **Criteri di accettazione:**
  * Tramite Django Admin (`gestione`), l'amministratore può attivare o disattivare una fonte e aggiornarne i parametri di connessione.
  * Una fonte disattivata viene immediatamente esclusa dalle successive richieste di acquisizione.

#### `R-08` — Configurazione dei parametri del motore di analisi (`UC9`)
* **User Story:** Come **amministratore**, voglio **configurare i parametri operativi del motore di analisi (passo della griglia temporale, soglia di rilevamento anomalie, TTL della cache)**, in modo da **calibrare il comportamento statistico e le prestazioni del sistema**.
* **Criteri di accettazione:**
  * I parametri modificati tramite Django Admin vengono forniti al dominio attraverso l'interfaccia `IConfigurazione`.
  * Le elaborazioni successive utilizzano i nuovi parametri senza richiedere il riavvio dell'applicazione.

#### `R-09` — Esposizione della previsione aggregata tramite API REST (`UC6`)
* **User Story:** Come **applicazione client esterna**, voglio **interrogare un endpoint REST/JSON specificando località (o coordinate), variabile e intervallo temporale**, in modo da **integrare le previsioni aggregate e l'indice di concordanza in altri software**.
* **Criteri di accettazione:**
  * L'endpoint REST (`IPrevisioniPubbliche`) restituisce un payload JSON ben formato (HTTP `200 OK`) contenente metadati della località, serie aggregata, indice di concordanza e segnalazione di eventuali anomalie.
  * In caso di parametri mancanti o non validi, restituisce HTTP `400 Bad Request` con descrizione strutturata dell'errore.

#### `R-10` — Autenticazione e gestione credenziali per client API esterni (`UC7`)
* **User Story:** Come **applicazione client esterna** (tramite gestione amministrativa), voglio **autenticare le mie richieste API tramite API key / token dedicato e poter revocare o rigenerare le credenziali**, in modo da **accedere al servizio in sicurezza e rispettare i limiti di utilizzo (rate-limit)**.
* **Criteri di accettazione:**
  * Le richieste verso `IPrevisioniPubbliche` prive di API key valida vengono respinte con HTTP `401 Unauthorized` o `403 Forbidden`.
  * L'amministratore può emettere, sospendere o revocare le credenziali dei client esterni dal componente `gestione`.

#### `R-11` — Raccolta periodica di previsioni e dati osservati tramite scheduler (`UC10`)
* **User Story:** Come **scheduler automatico**, voglio **salvare periodicamente nel database storico le previsioni emesse dalle fonti e i successivi dati meteorologici osservati per località monitorate**, in modo da **costruire una base dati oggettiva per valutare l'accuratezza delle fonti nel tempo**.
* **Criteri di accettazione:**
  * L'esecuzione del task pianificato memorizza tramite `storico` e `IPersistenza` le coppie (previsione storica, valore osservato reale) associate a fonte, località, variabile e timestamp di riferimento.
  * L'esecuzione è idempotente (non genera record duplicati per lo stesso slot già archiviato).

#### `R-12` — Calcolo accuratezza storica, aggiornamento pesi e consultazione (`UC11`, `UC5`)
* **User Story:** Come **scheduler automatico** (per l'aggiornamento) e come **utente** (per la consultazione), voglio **che il sistema calcoli metriche di errore storico (es. MAE/RMSE) per aggiornare automaticamente i pesi delle fonti e li mostri nell'interfaccia web**, in modo da **migliorare l'aggregazione pesata e informare l'utente su quale fonte sia storicamente più affidabile**.
* **Criteri di accettazione:**
  * Il componente `storico` calcola periodicamente l'errore medio (es. MAE) per ciascuna fonte e aggiorna i relativi pesi normalizzati ($\sum w_i = 1$).
  * L'utente può consultare nella pagina web la classifica/tabella dell'accuratezza storica e dei pesi correnti per la località selezionata.

---

## 3. Scenari Principali (Flussi di Esecuzione)

### Scenario S-01: Consultazione previsione aggregata, confronto e concordanza (`R-01` → `R-06`)
1. L'utente accede all'interfaccia web (`Client web`) e inserisce il nome di una località nella barra di ricerca (`R-01`).
2. `Servizio previsioni` interroga `Localizzazione` (`ILocalita`), che chiama il `Servizio di geocoding` e restituisce le coordinate geografiche.
3. L'utente seleziona la variabile meteorologica e l'orizzonte temporale (`R-02`).
4. `Servizio previsioni` verifica tramite `ICache` se esiste una risposta valida in cache; in caso di cache miss, invoca `Acquisizione` (`IAcquisizione`), che interroga in parallelo gli adattatori delle fonti attive (`Adattatore fonte 1..n`).
5. `Acquisizione` invia i dati grezzi a `Normalizzazione` (`INormalizzazione`), che uniforma unità di misura, fusi orari e allinea le serie sulla griglia temporale comune (`R-03`).
6. `Servizio previsioni` passa le serie normalizzate al `Motore di analisi` (`IAnalisi`), che calcola statistiche aggregate, pesi, indice di concordanza e anomalie.
7. L'app Django `web` renderizza la pagina con la sintesi aggregata (`R-04`), la tabella/grafico di confronto tra le fonti (`R-05`) e l'indicatore di concordanza con eventuali alert sulle anomalie (`R-06`).

### Scenario S-02: Aggiornamento storico dell'affidabilità delle fonti (`R-11` → `R-12`)
1. Lo `Scheduler` attiva il job periodico di archiviazione (`R-11`).
2. Il componente `storico` acquisisce le previsioni correnti e i dati osservati relativi agli intervalli trascorsi, salvandoli nel database tramite `IPersistenza`.
3. Lo `Scheduler` attiva il ricalcolo dell'accuratezza (`R-12`): `storico` confronta previsioni passate e osservazioni reali, calcola l'errore per fonte e aggiorna i pesi utilizzati nelle successive aggregazioni e mostrati all'utente (`UC5`).

---

## 4. Requisiti Non Funzionali e Vincoli (`V-01` – `V-05`)
* **`RNF-01` (Disaccoppiamento architetturale — `V-04`, `ADR-001`):** i moduli di dominio (`Localizzazione`, `Acquisizione`, `Normalizzazione`, `Motore di analisi`, `Servizio previsioni`) devono essere implementati in Python puro senza dipendenze dirette dal framework Django, comunicando con l'infrastruttura tramite interfacce dedicate (`ICache`, `IConfigurazione`).
* **`RNF-02` (Estensibilità delle fonti — `ADR-001`):** l'aggiunta di un nuovo provider meteorologico deve richiedere esclusivamente l'implementazione di un nuovo adattatore conforme a `IAcquisizione` e la sua registrazione in configurazione, senza modificare `Normalizzazione` o `Motore di analisi`.
* **`RNF-03` (Resilienza e gestione rate-limit — `V-02`):** il sistema deve utilizzare il meccanismo di caching (`ICache`) per evitare chiamate ripetute verso le API pubbliche gratuite e deve continuare a fornire risultati anche in caso di indisponibilità temporanea di una singola fonte esterna.
* **`RNF-04` (Qualità del codice e copertura test — `V-05`, `ADR-002`):** il codice deve superare i controlli statici (`Ruff`), mantenere una complessità ciclomatica contenuta (`Radon`) e disporre di test automatici (`pytest` con mock HTTP `responses`) con copertura misurata tramite `pytest-cov`.
* **`RNF-05` (Riproducibilità — `V-05`, `ADR-002`):** l'intera applicazione deve essere eseguibile in locale tramite `requirements.txt` e tramite container `Docker` / `Docker Compose`.