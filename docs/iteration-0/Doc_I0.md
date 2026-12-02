# Iterazione 0

**Progetto:** Weather Aggregator\
**Team:** Algeri Nicola, Bertoli Marco\
**Corso:** Progettazione, Algoritmi e Computabilità (a.a. 2026/27)

---

## 1. Obiettivo dell'iterazione

Secondo il processo agile AMDD adottato (linee guida del corso, Passo 2.1), l'iterazione 0 ha l'obiettivo di:

- analizzare e consolidare i requisiti iniziali;
- modellare i casi d'uso principali;
- definire una prima configurazione dell'architettura a runtime mediante diagrammi UML dei componenti e di deployment;
- identificare i principali sottosistemi e componenti, le interfacce essenziali e la loro distribuzione sull'infrastruttura di computazione.

L'iterazione 0 non produce codice applicativo: i suoi risultati sono i modelli e le decisioni su cui si baseranno le iterazioni successive.

## 2. Artefatti prodotti

| Artefatto | Percorso |
|---|---|
| Roadmap dei requisiti e registro ADR | [Foglio condiviso](https://docs.google.com/spreadsheets/d/10ADHtKi5Zg1J3i9NpSl39cSRpWYiTWRaKsadT5ev3OQ/edit?usp=sharing) (`roadmap_requisiti_iterazioni.xlsx`) |
| Diagramma dei casi d'uso | `requirements/casi-d-uso.puml`, `requirements/casi-d-uso.png` |
| Diagramma dei componenti | `architecture/componenti.puml`, `architecture/componenti.png` |
| Diagramma di deployment | `architecture/deployment.puml`, `architecture/deployment.png` |
| Documento di architettura | [`architecture/architettura.md`](architecture/architettura.md) |
| Architecture Decision Records | `adr/ADR-001…ADR-003` e registro ADR nel foglio condiviso |

I diagrammi sono realizzati con PlantUML; le immagini sono generate dai sorgenti `.puml` (vincolo V-03).

## 3. Stack tecnologico e tool chain

Lo stack e la tool chain sono descritti nel [README del progetto](../../README.md) (sezione 6) e motivati in **ADR-001** (stack Python + Django) e **ADR-002** (tool chain di sviluppo, verifica e qualità). Nella roadmap corrispondono ai vincoli V-04 e V-05.

## 4. Requisiti iniziali

I requisiti iniziali sono registrati nella roadmap dei requisiti. In questa iterazione sono stati formalizzati i seguenti vincoli:

| ID | Tipo | Descrizione sintetica | ADR |
|---|---|---|---|
| V-01 | Vincolo | Sviluppo secondo il processo AMDD e documentazione come da linee guida | — |
| V-02 | Vincolo | Uso di API meteorologiche pubbliche gratuite nel rispetto di termini d'uso e licenze | — |
| V-03 | Tecnico | Modellazione UML con PlantUML, versionata nel repository | — |
| V-04 | Tecnico | Stack Python 3.12+ e Django con dominio disaccoppiato dal framework | ADR-001 |
| V-05 | Tecnico | Tool chain di modellazione, versionamento, test, qualità, CI/CD e containerizzazione | ADR-002 |
| V-06 | Tecnico | Architettura a runtime per sottosistemi, distribuita con Docker Compose | ADR-001, ADR-003 |


V-04 e V-05 sono stati definiti in questa iterazione, ma la loro realizzazione (inizializzazione del progetto Django e configurazione della tool chain) è pianificata per l'iterazione 1.

> **[Sezione da completare]** Requisiti funzionali e non funzionali consolidati, con criteri di accettazione e riferimenti alla roadmap.

## 5. Casi d'uso

![Diagramma dei casi d'uso](requirements/Use_case_diagram.png)

### 5.1 Attori

| Attore | Tipo | Descrizione |
|---|---|---|
| Utente | Primario | Utente anonimo che consulta le previsioni tramite l'interfaccia web |
| Amministratore | Primario | Gestisce le fonti meteorologiche e i parametri di analisi |
| Applicazione client esterna | Primario | Sistema esterno che utilizza il servizio aggregato tramite API |
| Scheduler (tempo) | Primario | Avvia periodicamente la raccolta dei dati e l'aggiornamento dell'accuratezza |
| Servizio meteo esterno | Secondario | Fornisce le previsioni meteorologiche di base |
| Servizio di geocoding | Secondario | Converte il nome di una località in coordinate geografiche |

La presenza dell'applicazione client esterna e dei servizi meteo esterni tra gli attori recepisce l'indicazione della docente di rendere espliciti sia i sistemi che si collegano al servizio aggregato sia quelli che forniscono i servizi meteorologici di base.

### 5.2 Casi d'uso

| ID | Caso d'uso | Attore primario |
|---|---|---|
| UC1 | Cercare una località | Utente |
| UC2 | Consultare la previsione aggregata | Utente |
| UC3 | Confrontare le previsioni delle singole fonti | Utente |
| UC4 | Consultare concordanza e previsioni anomale (estende UC2) | Utente |
| UC5 | Consultare l'affidabilità storica delle fonti | Utente |
| UC6 | Richiedere la previsione aggregata tramite API | Applicazione client esterna |
| UC7 | Gestire le credenziali di accesso alle API | Applicazione client esterna |
| UC8 | Gestire le fonti meteorologiche | Amministratore |
| UC9 | Configurare i parametri di analisi | Amministratore |
| UC10 | Raccogliere previsioni e dati osservati | Scheduler |
| UC11 | Aggiornare l'accuratezza e i pesi delle fonti | Scheduler |

Il comportamento comune "Acquisire e normalizzare le previsioni" è incluso (`<<include>>`) da UC2, UC3, UC6 e UC10. UC4 estende UC2 nel punto di estensione *dettaglio analisi*, quando l'utente richiede il dettaglio della concordanza e delle anomalie.

> **[Sezione da completare]** Scenari (passi principali e alternativi) dei casi d'uso rilevanti.

## 6. Architettura iniziale

La descrizione completa di sottosistemi, componenti, interfacce e distribuzione è nel documento [`architecture/architettura.md`](architecture/architettura.md). Di seguito una sintesi.

### 6.1 Sottosistemi e componenti

- **Dominio** (Python, indipendente da Django): Servizio previsioni, Localizzazione, Acquisizione (con un adattatore per ciascuna fonte), Normalizzazione, Motore di analisi.
- **Applicazione Django**: app `web`, `api`, `gestione`, `storico` e componente di Infrastruttura (ORM e cache).
- **Persistenza**: database relazionale (SQLite in sviluppo, PostgreSQL nell'ambiente Docker).
- **Servizi esterni**: servizi meteorologici e servizio di geocoding.

Il dominio definisce le interfacce di cui ha bisogno (`ICache`, `IConfigurazione`), che sono implementate dall'applicazione Django: le dipendenze sono quindi orientate verso il dominio, come stabilito in ADR-001.

![Diagramma dei componenti](architecture/component_diagram.png)

### 6.2 Distribuzione

Il sistema è distribuito con Docker Compose su tre container: `app` (Python 3.12 + Django), `scheduler` (stessa immagine, esecuzione periodica della raccolta) e `db` (PostgreSQL). I client (browser dell'utente e dell'amministratore, applicazione esterna) comunicano con il container `app` via HTTP; i container `app` e `scheduler` interrogano i servizi esterni via HTTPS.

![Diagramma di deployment](architecture/deployment_diagram.png)

## 7. Decisioni architetturali

| ID | Titolo | Stato |
|---|---|---|
| ADR-001 | Adozione dello stack tecnologico Python + Django | Accepted |
| ADR-002 | Definizione della tool chain di sviluppo, verifica e qualità | Accepted |
| ADR-003 | Architettura a runtime: monolite Django modulare distribuito con Docker Compose | Accepted |

Il dettaglio di ciascun ADR (contesto, alternative, decisione, motivazione e conseguenze) è riportato nel registro ADR.

## 8. Chiusura dell'iterazione

### 8.1 Checklist (linee guida, sezione 6)

| Voce | Stato |
|---|---|
| Idea di progetto concordata con il docente | Completato |
| Tool chain definita | Completato (ADR-002) |
| Stack tecnologico definito | Completato (ADR-001) |
| Repository condiviso inizializzato e struttura delle iterazioni definita | Completato |
| Requisiti iniziali raccolti e organizzati | In corso |
| Casi d'uso iniziali modellati | Completato |
| Architettura iniziale rappresentata con componenti e deployment | Completato |

### 8.2 Problemi aperti e attività per il backlog

- Completare il consolidamento dei requisiti funzionali e non funzionali.
- Descrivere gli scenari dei casi d'uso principali.
- Verificare l'accesso alle API meteorologiche selezionate con una chiamata di prova per fonte (V-02).
- Definire l'insieme iniziale delle variabili meteorologiche.