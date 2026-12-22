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


## 10. Struttura del repository

Il repository è organizzato secondo le linee guida del processo agile **AMDD** e riflette la separazione architetturale tra documentazione delle iterazioni, layer di dominio in Python puro, applicazioni web/infrastrutturali Django, suite di test e report di qualità:

```text
Weather-Aggregator/
├── .github/
│   └── workflows/
│       └── ci.yml                  # Pipeline CI GitHub Actions (Ruff, Radon, pytest)
├── docs/
│   └── iteration-0/
│       ├── architecture/           # Diagrammi UML componenti/deployment (.puml, immagini) e architettura.md
│       ├── requirements/           # Diagramma casi d'uso (.puml, immagini) e analisi requisiti (requisiti.md)
│       └── adr/                    # Architecture Decision Records (ADR-001 .. ADR-003)
├── reports/                        # Report di qualità archiviati per iterazione (pytest-cov, Ruff, Radon)
├── src/
│   ├── manage.py                   # Entry point CLI di Django
│   ├── weather_aggregator/         # Configurazione centrale Django (settings, urls, wsgi/asgi)
│   ├── domain/                     # Layer di dominio in Python puro (zero dipendenze da Django)
│   │   ├── modello.py              # Classi di dati del dominio (Localita, Variabile, SerieTemporale, PrevisioneAggregata...)
│   │   ├── porte.py                # Interfacce verso l'infrastruttura implementate da Django (ICache, IConfigurazione)
│   │   ├── servizio_previsioni.py  # Orchestratore del dominio (interfaccia IPrevisioni)
│   │   ├── localizzazione/         # Geocoding e risoluzione coordinate (ILocalita)
│   │   ├── acquisizione/           # Adattatori verso API meteo esterne (IAcquisizione, IFonteMeteo)
│   │   ├── normalizzazione/        # Conversione unità, fusi orari e griglia temporale (INormalizzazione)
│   │   └── analisi/                # Statistiche aggregate, concordanza e rilevamento outlier (IAnalisi)│   ├── web/                        # App Django: interfaccia web HTML/CSS e grafici Chart.js
│   ├── api/                        # App Django: endpoint REST/JSON pubblici (IPrevisioniPubbliche)
│   ├── gestione/                   # App Django: pannello admin per fonti, parametri e API key
│   ├── storico/                    # App Django: raccolta periodica e calcolo accuratezza storica
│   └── infrastruttura/             # App Django: modelli ORM, persistenza DB e caching
├── tests/
│   ├── unit/                       # Test unitari sul layer di dominio (con mock HTTP responses)
│   └── integration/                # Test di integrazione su viste, endpoint REST, ORM e cache Django
├── .env.example                    # Template delle variabili d'ambiente richieste (senza segreti)
├── .gitignore                      # Esclusioni Git (.venv, .env, configurazioni IDE...)
├── Dockerfile                      # Immagine container Python 3.12 + Django
├── docker-compose.yml              # Orchestrazione multi-container (app, scheduler, db PostgreSQL)
├── pyproject.toml                  # Configurazione centralizzata di pytest, pytest-cov e Ruff
├── requirements.txt                # Dipendenze Python fissate del progetto
└── README.md                       # Panoramica del progetto e struttura del repository

```

## 11. Build, avvio e test

Le istruzioni per installare, avviare e testare il sistema saranno aggiunte a partire dall'iterazione 1, insieme alla prima versione del codice.