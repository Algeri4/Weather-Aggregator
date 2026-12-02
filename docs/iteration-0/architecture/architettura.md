# Architettura iniziale — Iterazione 0

Questo documento identifica i principali sottosistemi e componenti di Weather-Aggregator, le interfacce essenziali tra di essi e la loro distribuzione sull'infrastruttura di computazione.

Diagrammi di riferimento:
- diagramma dei componenti: `componenti.puml` / `componenti.png`;
- diagramma di deployment: `deployment.puml` / `deployment.png`.
  Le operazioni elencate per ciascuna interfaccia sono indicative: saranno precisate (parametri, tipi, errori) nelle iterazioni in cui i relativi requisiti verranno implementati.

---

## 1. Sottosistemi

| Sottosistema | Responsabilità | Dipendenze |
|---|---|---|
| **Dominio** | Logica applicativa: acquisizione delle previsioni, normalizzazione, analisi statistica e aggregazione. È scritto in Python puro e non dipende da Django (ADR-001). | Solo le proprie interfacce (porte), implementate da altri sottosistemi |
| **Applicazione Django** | Presentazione web, API pubblica, amministrazione, raccolta periodica e persistenza. Implementa le porte definite dal dominio. | Dominio, database |
| **Persistenza** | Memorizzazione di configurazione, credenziali, previsioni storiche, dati osservati e cache delle risposte. | — |
| **Servizi esterni** | Forniscono le previsioni meteorologiche e la conversione da nome di località a coordinate. Non sono sviluppati dal team. | — |

## 2. Componenti

### 2.1 Dominio

| Componente | Responsabilità | Interfacce fornite | Interfacce richieste |
|---|---|---|---|
| Servizio previsioni | Coordina il flusso: località → acquisizione → analisi. | `IPrevisioni` | `ILocalita`, `IAcquisizione`, `IAnalisi` |
| Localizzazione | Converte il nome di una località in coordinate geografiche. | `ILocalita` | API REST geocoding |
| Acquisizione | Interroga le fonti meteo tramite un adattatore per fonte e restituisce dati normalizzati; usa la cache per limitare le chiamate. | `IAcquisizione` | `INormalizzazione`, `ICache`, API REST meteo |
| Normalizzazione | Uniforma unità di misura, fusi orari e dati mancanti; allinea le serie su una griglia temporale comune. | `INormalizzazione` | — |
| Motore di analisi | Calcola statistiche aggregate, anomalie, indice di concordanza e media pesata. | `IAnalisi` | `IConfigurazione` |

### 2.2 Applicazione Django

| Componente | Responsabilità | Interfacce fornite | Interfacce richieste |
|---|---|---|---|
| App `web` | Pagine HTML per l'utente (ricerca, previsione aggregata, confronto, grafici). | HTTP (pagine HTML) | `IPrevisioni` |
| App `api` | Endpoint REST/JSON per le applicazioni client esterne. | `IPrevisioniPubbliche` | `IPrevisioni`, `IAutenticazione` |
| App `gestione` | Gestione di fonti, parametri di analisi e credenziali API; interfaccia di amministrazione (Django admin). | HTTP (Django admin), `IAutenticazione`, `IConfigurazione` | `IPersistenza` |
| App `storico` | Raccolta periodica di previsioni e dati osservati; calcolo dell'accuratezza delle fonti. | — | `IAcquisizione`, `IAnalisi`, `IPersistenza` |
| Infrastruttura | Accesso ai dati tramite ORM e implementazione della cache. | `IPersistenza`, `ICache` | Database |

## 3. Interfacce essenziali

| Interfaccia | Fornita da | Usata da | Operazioni principali (indicative) |
|---|---|---|---|
| `IPrevisioni` | Servizio previsioni | `web`, `api` | ottenere la previsione aggregata per località, intervallo e variabili; ottenere il confronto tra le fonti |
| `IPrevisioniPubbliche` | `api` | Applicazione client esterna | richiesta HTTP della previsione aggregata con risposta JSON |
| `IAutenticazione` | `gestione` | `api` | verificare la validità di una credenziale API |
| `ILocalita` | Localizzazione | Servizio previsioni | cercare località per nome e restituirne le coordinate |
| `IAcquisizione` | Acquisizione | Servizio previsioni, `storico` | acquisire le previsioni normalizzate per coordinate e intervallo |
| `INormalizzazione` | Normalizzazione | Acquisizione | convertire in formato comune; allineare le serie temporali |
| `IAnalisi` | Motore di analisi | Servizio previsioni, `storico` | calcolare statistiche, anomalie, concordanza, aggregazione pesata |
| `ICache` | Infrastruttura | Acquisizione | leggere e scrivere risposte con durata di validità |
| `IConfigurazione` | `gestione` | Motore di analisi | leggere fonti attive, pesi e parametri di analisi |
| `IPersistenza` | Infrastruttura | `gestione`, `storico` | salvare e leggere configurazione, credenziali, previsioni e osservazioni |
| API REST meteo | Servizi meteo esterni | Adattatori delle fonti | interfaccia definita da ciascun fornitore |
| API REST geocoding | Servizio di geocoding | Localizzazione | interfaccia definita dal fornitore |

`ICache` e `IConfigurazione` sono definite dal dominio e implementate dall'applicazione Django: in questo modo il dominio non dipende dal framework, come stabilito in ADR-001.

## 4. Distribuzione sull'infrastruttura

Il sistema è distribuito con Docker Compose su un unico server applicativo.

| Nodo | Ambiente di esecuzione | Elementi distribuiti |
|---|---|---|
| Dispositivo utente | Browser web | Pagine HTML/CSS e grafici Chart.js |
| Dispositivo amministratore | Browser web | Pagine Django admin |
| Host dell'applicazione esterna | — | Applicazione client esterna (non sviluppata dal team) |
| Server applicativo — container `app` | Python 3.12 + Django | App Django (`web`, `api`, `gestione`, `storico`) e package di dominio |
| Server applicativo — container `scheduler` | Python 3.12 + Django (stessa immagine di `app`) | Comando Django di raccolta eseguito periodicamente |
| Server applicativo — container `db` | PostgreSQL (in sviluppo locale: SQLite, ADR-001) | Dati applicativi, storico e cache |
| Internet | — | Servizi meteo esterni e servizio di geocoding |

| Collegamento | Protocollo |
|---|---|
| Browser ↔ container `app` | HTTP (pagine HTML, Django admin) |
| Applicazione esterna ↔ container `app` | HTTP, REST/JSON |
| Container `app` / `scheduler` ↔ container `db` | TCP (ORM di Django) |
| Container `app` / `scheduler` ↔ servizi esterni | HTTPS, REST/JSON |

## 5. Decisioni da registrare come ADR

Le seguenti scelte, adottate in questo documento, vanno confermate e registrate nel registro ADR:
- **esecuzione periodica della raccolta** in un container dedicato che esegue un comando Django (alternativa: cron sull'host);
- **cache memorizzata nel database** PostgreSQL tramite il cache framework di Django, senza introdurre servizi aggiuntivi;
- **SQLite in sviluppo locale e PostgreSQL nell'ambiente Docker**, coerentemente con lo stack dichiarato;
- **Django admin** come interfaccia dell'amministratore.
 