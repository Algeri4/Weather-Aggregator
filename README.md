# *Weather Aggregator*

**Proposta di progetto — Progettazione, Algoritmi e Computabilità (a.a. 2026/27)**

| Componente del team | Matricola |
|---|---|
| Algeri Nicola | 1092461 |
| Bertoli Marco | 1092563 |
| Fiorentini Davide | 1091979 |
| Magli Federico | 1093980 |

---

## 1. Contesto e problema

Quando dobbiamo pianificare un'attività all'aperto di qualsiasi tipo (un'uscita in bicicletta, un'escursione in montagna, un picnic, ...) consultiamo spesso diversi servizi meteorologici, in quanto le previsioni che vediamo online possono differire in modo significativo l'una dall'altra.

Il confronto manuale è, però, laborioso e richiede molto tempo. Inoltre non fornisce nessuna indicazione quantitativa su quanto le previsioni siano concordi, né su quale fonte sia storicamente la più affidabile.

## 2. Obiettivo del progetto

L'obiettivo del progetto è quello di fornire un sistema software per l'acquisizione, l'aggregazione, il confronto e la valutazione dell'affidabilità di previsioni meteo provenienti da modelli e servizi diversi tra loro.

Non vogliamo produrre nuove previsioni meteorologiche, ma ci focalizzeremo sull'integrazione di dati eterogenei che arrivano da fonti esterne e sulla loro elaborazione mediante algoritmi di aggregazione, analisi della dispersione e individuazione delle anomalie.

Dati un luogo e un intervallo di tempo scelti dall'utente, il sistema risponderà alle seguenti domande:

- qual è la previsione aggregata per una determinata variabile meteorologica?
- quanto concordano tra loro le diverse fonti?
- quali fonti forniscono previsioni anomale rispetto alle altre?
- quali fonti si sono dimostrate storicamente più accurate per quella località e per quella variabile?

## 3. Funzionalità previste

- Ricerca di una località e conversione in coordinate geografiche (geocoding).
- Acquisizione delle previsioni da più modelli e servizi meteorologici tramite API pubbliche gratuite.
- Normalizzazione dei dati: unità di misura, fusi orari, risoluzione temporale, dati mancanti.
- Allineamento temporale delle serie provenienti da fonti con passi temporali diversi.
- Calcolo di statistiche aggregate: media, mediana, minimo, massimo, deviazione standard.
- Individuazione e segnalazione delle previsioni anomale.
- Calcolo di un indice di concordanza tra le fonti.
- Aggregazione pesata delle previsioni.
- Visualizzazione dei risultati: previsione aggregata, confronto tra fonti, evoluzione temporale.
- *(Estensione)* Valutazione dell'accuratezza storica delle fonti, confrontando previsioni passate e dati osservati, e calcolo automatico dei pesi.

## 4. Nucleo algoritmico

Il sistema si baserà su algoritmi di elaborazione dei dati: allineamento su una griglia temporale comune di serie eterogenee, aggregazione statistica, individuazione delle previsioni anomale, calcolo di un indice di concordanza tra le fonti e aggregazione pesata. Definiremo e analizzeremo gli algoritmi nel corso dello sviluppo.

## 5. Architettura concettuale
```mermaid
flowchart TD
  A["Acquisizione dati\nAPI multiple\ngeocoding\ncaching"] --> B["Normalizzazione\nunità · timestamp\ndati mancanti\nallineamento"]
  B --> C["Motore di analisi\nstatistiche · anomalie\npesi · concordanza"]
  C --> D["Risultati\nprevisione aggr.\nconcordanza\ngrafici"]
```

Integreremo ogni fonte con un adattatore dedicato, così da poter aggiungere nuove fonti senza modificare il motore di analisi.

L'architettura a runtime (sottosistemi, componenti, interfacce e distribuzione) è descritta nella documentazione dell'iterazione 0: [`docs/iteration-0`](docs/iteration-0/Doc_I0.md), con il diagramma dei componenti, il diagramma di deployment e il documento [`architettura.md`](docs/iteration-0/architecture/architettura.md). Le decisioni architetturali sono registrate come Architecture Decision Records (ADR).

## 6. Stack tecnologico e tool chain
In accordo con la decisione architetturale **ADR-001**, il progetto adotta lo stack **Python + Django**, mantenendo il layer di dominio (*Acquisizione*, *Normalizzazione* e *Motore di analisi*) disaccoppiato dal framework web.

**Stack tecnologico:**
* **Linguaggio e runtime:** Python 3.12+
* **Framework web e persistenza:** Django (routing, template HTML, ORM su SQLite/PostgreSQL e caching per rispettare i rate-limit delle API esterne)
* **Comunicazione e dati:** API REST/JSON (`requests`) e librerie Python per parsing ed elaborazione statistica
* **Visualizzazione:** HTML5/CSS3 con template Django e grafici interattivi su browser (es. Chart.js)

**Tool chain:**
* **Modellazione UML e documentazione:** PlantUML (sorgenti `.puml` + immagini generate)
* **Repository e code review:** Git e GitHub (branch e Pull Request collegate ai requisiti)
* **Gestione dipendenze e ambiente:** `venv` + `pip` (`requirements.txt`)
* **Test unità, integrazione e API:** `pytest`, `pytest-django`, `responses` (mock HTTP) e Postman
* **Copertura dei test:** `pytest-cov` (`coverage.py`)
* **Analisi statica e metriche di qualità:** `Ruff` (linting/stile) e `Radon` (complessità ciclomatica e indice di manutenibilità)
* **Pipeline CI/CD:** GitHub Actions
* **Distribuzione ed esecuzione:** Docker e Docker Compose

## 7. Tipologia di client
Il sistema sarà sviluppato come **applicazione web** accessibile via browser (layout responsive per desktop e mobile), senza necessità di installare client nativi. Tramite l'interfaccia web l'utente potrà ricercare una località, impostare l'intervallo temporale e consultare la previsione aggregata, il confronto tra le diverse fonti, l'indice di concordanza, le eventuali anomalie e l'andamento temporale tramite tabelle e grafici.

## 8. Variabili meteorologiche

Il sistema analizza le seguenti variabili, con un orizzonte di previsione di **72 ore** a passo orario:

| Variabile | Descrizione | Unità di misura |
|---|---|---|
| Temperatura | Temperatura dell'aria a 2 m dal suolo | °C |
| Precipitazioni | Quantità di precipitazione nell'ora | mm |
| Vento | Velocità media del vento a 10 m dal suolo | km/h |

## 9. Documentazione e Pianificazione

- **[Roadmap dei requisiti per le iterazioni e registro ADR](https://docs.google.com/spreadsheets/d/10ADHtKi5Zg1J3i9NpSl39cSRpWYiTWRaKsadT5ev3OQ/edit?usp=sharing)**
- **Documentazione delle iterazioni:**
  - [Iterazione 0](docs/iteration-0/Doc_I0.md)
  - [Iterazione 1](docs/iteration-1/Doc_I1.md)
  - [Iterazione 2](docs/iteration-2/Doc_I2.md)
  - [Iterazione 3](docs/iteration-3/Doc_I3.md)


## 10. Struttura del repository

Il repository è organizzato secondo le linee guida del processo agile **AMDD**: documentazione per iterazione, layer di dominio in Python puro, applicazioni Django, suite di test e report di qualità.

```text
Weather-Aggregator/
├── .github/
│   └── workflows/
│       └── ci.yml                      # Pipeline GitHub Actions: Ruff, Radon, pytest
├── docs/
│   ├── iteration-0/
│   │   ├── Doc_I0.md                   # Documento dell'iterazione 0
│   │   ├── ApiRequestDescription.md    # Fonti meteo: richieste, campi, unità, termini d'uso
│   │   ├── architecture/               # Diagrammi dei componenti e di deployment, architettura.md
│   │   └── requirements/               # Diagramma dei casi d'uso e requisiti.md
│   ├── iteration-1/
│   │   ├── Doc_I1.md                   # Documento dell'iterazione 1
│   │   ├── caching_pseudocodice_complessita.md   # Caching (R-05): pseudocodice e complessità
│   │   ├── adr/                        # ADR-004 (contratto comune degli adattatori)
│   │   └── architecture/               # Diagrammi delle classi, dei componenti e di sequenza
│   ├── iteration-2/
│   │   ├── Doc_I2.md                   # Documento dell'iterazione 2
│   │   ├── api.md                      # API REST: autenticazione, parametri, risposte ed errori
│   │   └── architecture/               # Diagramma di sequenza S-03 (API REST)
│   └── iteration-3/
│       ├── Doc_I3.md                   # Documento dell'iterazione 3 (finale)
│       └── architecture/               # Diagramma dei componenti e di sequenza S-04
├── reports/                            # Report di qualità per iterazione (iterN-*: pytest-cov, Ruff, Radon)
├── src/
│   ├── manage.py                       # Entry point da riga di comando di Django
│   ├── weather_aggregator/             # Configurazione Django e composizione delle dipendenze
│   ├── domain/                         # Layer di dominio in Python puro, senza dipendenze da Django
│   │   ├── modello.py                  # Classi di dati (Localita, Variabile, IntervalloTemporale,
│   │   │                               #   SerieGrezza, SerieTemporale, Statistiche, Anomalia, ...)
│   │   ├── porte.py                    # Porte verso l'infrastruttura (ICache, IConfigurazione)
│   │   ├── servizio_previsioni.py      # Orchestratore dei casi d'uso (IPrevisioni)
│   │   ├── localizzazione/             # Geocoding Open-Meteo (ILocalita, GeocoderOpenMeteo)
│   │   ├── acquisizione/               # AdattatoreMeteo, cinque adattatori, GestoreAcquisizione
│   │   ├── normalizzazione/            # Conversione di unità e allineamento sulla griglia oraria
│   │   └── analisi/                    # Statistiche, concordanza, anomalie (MotoreAnalisi),
│   │                                   #   MAE, RMSE e pesi di affidabilità
│   ├── web/                            # App Django: viste /cerca, /previsione e /affidabilita,
│   │                                   #   template, Chart.js
│   ├── api/                            # App Django: endpoint REST/JSON /api/v1/forecast/ (API key)
│   ├── gestione/                       # App Django: fonti, parametri di analisi e API key in Django
│   │                                   #   Admin (ConfigurazioneDjango, autenticazione dei client)
│   ├── storico/                        # App Django: raccolta dello storico, metriche e pesi,
│   │                                   #   consultazione (comandi per lo scheduler)
│   └── infrastruttura/                 # App Django: cache, persistenza dello storico, località monitorate
├── tests/
│   ├── fixtures/                       # Risposte JSON di esempio delle fonti, usate dai test
│   └── unit/                           # Test di dominio, viste, API, Admin, cache e storico
│                                       #   (HTTP simulato)
├── avvia.bat                           # Avvio rapido su Windows (crea .venv al primo avvio)
├── .env.example                        # Variabili d'ambiente richieste, senza valori
├── .gitignore
├── Dockerfile                          # Immagine Python 3.12 + Django
├── docker-compose.yml                  # Container app, scheduler (storico ogni 6 ore) e db PostgreSQL
├── pyproject.toml                      # Configurazione di pytest, pytest-cov e Ruff
├── requirements.txt                    # Dipendenze Python
├── LICENSE                             # Licenza MIT
└── README.md
```

## 11. Build, avvio e test

### 11.1 Avvio rapido su Windows

Con Python 3.12 o successivo installato, basta un doppio clic su `avvia.bat` nella cartella principale. Al primo avvio crea l'ambiente virtuale `.venv` e installa le dipendenze (alcuni minuti); a ogni avvio applica le migrazioni, avvia il server e apre il browser su http://127.0.0.1:8000. Le dipendenze vengono reinstallate solo se `requirements.txt` cambia.

Se il file `.env` manca, `avvia.bat` lo segnala e il sito usa solo le fonti senza API key (vedi sotto). Le sezioni seguenti descrivono gli stessi passi da riga di comando.

### 11.2 Installazione manuale (prima volta)

Requisiti: Python 3.12 o successivo. Dalla cartella principale del repository (comandi per Windows; su Linux e macOS si usa `source .venv/bin/activate`):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Nel file `.env` vanno inserite le API key di Visual Crossing, WeatherAPI.com e OpenWeatherMap. Il file è escluso da Git e non deve essere pubblicato (NF-02). Senza chiavi il sistema funziona con le sole fonti che non le richiedono (Open-Meteo e MET Norway).

### 11.3 Avvio in locale

In locale si usa SQLite. Dalla cartella `src`, con l'ambiente virtuale attivo:

```bat
cd src
python manage.py migrate
python manage.py runserver
```

L'applicazione è disponibile su http://127.0.0.1:8000. `migrate` serve alla prima esecuzione e dopo ogni nuova migrazione: crea, tra l'altro, la tabella della cache, le cinque fonti predefinite e i parametri di analisi iniziali.

Le fonti, i parametri del motore di analisi e le API key dei client si gestiscono da Django Admin (http://127.0.0.1:8000/admin/, pulsante *Amministrazione* nelle pagine). Per accedere serve un utente amministratore, da creare una sola volta dalla cartella `src`:

```bat
python manage.py createsuperuser
```

### 11.4 Storico e affidabilità delle fonti

Le località di cui conservare lo storico si aggiungono in Django Admin (*Località monitorate*); compaiono anche nei risultati di ricerca. Lo storico si aggiorna con due comandi, eseguiti in sequenza ogni 6 ore dal container `scheduler` (intervallo modificabile con `SCHEDULER_INTERVALLO_SECONDI`) e lanciabili a mano dalla cartella `src`:

```bat
python manage.py raccogli_storico
python manage.py aggiorna_affidabilita
```

Il primo archivia previsioni e osservazioni; il secondo calcola MAE, RMSE e pesi di ogni fonte sugli ultimi 30 giorni (servono almeno 24 coppie per fonte). La classifica delle fonti si apre dalla pagina della previsione, con il collegamento *Affidabilità storica delle fonti* (pagina `/affidabilita`).

### 11.5 API REST

`GET /api/v1/forecast/` restituisce in JSON la previsione aggregata, l'indice di concordanza e le anomalie. Ogni richiesta deve contenere nell'header `X-API-Key` una chiave creata da Django Admin (*API key client*). Autenticazione, parametri, risposte ed errori sono descritti in [`docs/iteration-2/api.md`](docs/iteration-2/api.md).

### 11.6 Test e controlli di qualità

Dalla cartella principale, con l'ambiente virtuale attivo:

```bat
pytest                          # test con report di copertura (esclude i test "live")
pytest -m live                  # test con chiamate reali alle API (richiede le chiavi nel .env)
ruff check src tests            # analisi statica
ruff format --check src tests   # verifica della formattazione
radon cc src/domain -a -s       # complessità ciclomatica del dominio
```

Gli stessi controlli sono eseguiti da GitHub Actions su ogni push e Pull Request verso `main`.

### 11.7 Avvio con Docker

```bat
docker compose up --build
```

Avvia i container `app` (porta 8000), `scheduler` e `db` (PostgreSQL). All'avvio il container `app` applica le migrazioni, crea la tabella della cache e legge le API key dal file `.env` della cartella principale, se presente. L'applicazione è disponibile su http://127.0.0.1:8000.

L'utente amministratore per Django Admin si crea nel container:

```bat
docker compose exec app python src/manage.py createsuperuser
```

I test si possono eseguire anche dentro il container:

```bat
docker compose exec app pytest
```
 
