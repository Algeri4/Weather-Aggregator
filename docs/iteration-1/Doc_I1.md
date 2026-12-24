# Iterazione 1

**Progetto:** Weather Aggregator\
**Team:** Algeri Nicola, Bertoli Marco, Fiorentini Davide, Magli Federico\
**Corso:** Progettazione, Algoritmi e Computabilità (a.a. 2026/27)

---

## 1. Obiettivo dell'iterazione

Realizzare il primo incremento funzionante del sistema: l'utente cerca una località, seleziona una variabile meteorologica e un intervallo temporale e consulta la previsione aggregata calcolata a partire da più fonti, con il confronto tra le fonti, l'indice di concordanza e l'individuazione delle previsioni anomale.

L'iterazione comprende inoltre l'inizializzazione del progetto Django e la configurazione della tool chain (V-04, V-05), pianificate in questa iterazione durante l'iterazione 0.

## 2. Planning

### 2.1 Requisiti selezionati

| ID | Descrizione sintetica | Priorità | Responsabile | Dipendenze |
|---|---|---|---|---|
| R-01 | Ricerca località e geocoding (`UC1`) | Must | Algeri | — |
| R-02 | Previsione aggregata su variabile e intervallo temporale (`UC2`) | Must | Bertoli | R-01, R-05 |
| R-03 | Confronto tabellare e grafico tra le singole fonti (`UC3`) | Must | Fiorentini | R-02 |
| R-04 | Indice di concordanza e rilevamento delle previsioni anomale (`UC4`) | Must | Magli | R-02 |
| R-05 | Caching delle risposte e fallback su errori/timeout delle fonti | Should | [da assegnare] | — |
| NF-01 | Prestazioni e tempi di risposta | Must | [da assegnare] | R-02, R-05 |
| NF-03 | Portabilità e riproducibilità con Docker Compose | Must | [da assegnare] | V-05 |
| NF-04 | Qualità del codice, complessità e copertura dei test | Must | [da assegnare] | V-05 |
| V-04 | Inizializzazione del progetto Django con dominio disaccoppiato | Must | [da assegnare] | — |
| V-05 | Configurazione della tool chain | Must | [da assegnare] | V-04 |

I criteri di accettazione di ciascun requisito sono riportati in [`requisiti.md`](../iteration-0/requirements/requisiti.md) e nella [roadmap dei requisiti](https://docs.google.com/spreadsheets/d/10ADHtKi5Zg1J3i9NpSl39cSRpWYiTWRaKsadT5ev3OQ/edit?usp=sharing).

### 2.2 Ambito dell'incremento

- **Variabili meteorologiche:** temperatura (°C), precipitazioni (mm) e velocità del vento (km/h), con orizzonte di previsione di 72 ore a passo orario.
- **Fonti meteorologiche:** Open-Meteo, MET Norway, Visual Crossing, WeatherAPI.com e OpenWeatherMap, verificate con una chiamata di prova per fonte (V-02).

### 2.3 Rischi

| Rischio | Mitigazione |
|---|---|
| Limiti di utilizzo dei piani gratuiti delle API | Cache delle risposte con TTL configurabile (R-05) |
| Indisponibilità o lentezza di una fonte | Timeout di 3 s per adattatore ed esclusione della fonte dal calcolo corrente (NF-01, R-05) |
| Eterogeneità dei formati delle risposte JSON | Un adattatore per fonte con formato di uscita comune `SerieGrezza` e normalizzazione centralizzata (ADR-004) |
| Passo temporale diverso tra le fonti (OpenWeatherMap 3 h, MET Norway fino a 6 h) | Interpolazione lineare di temperatura e vento e ripartizione uniforme delle precipitazioni cumulate, con marcatura dei valori stimati (ADR-004) |
| Ampiezza dell'incremento (cinque requisiti funzionali) | Sviluppo nell'ordine delle dipendenze: R-01 → R-05 → R-02 → R-03 → R-04 |

## 3. Design

### 3.1 Diagramma delle classi del dominio

![Diagramma delle classi](architecture/class_diagram.png)

Il dominio è organizzato nei moduli di `src/domain/`:

- `modello.py`: classi di dati (`Localita`, `Variabile`, `IntervalloTemporale`, `SerieGrezza`, `SerieTemporale`, `Statistiche`, `Anomalia`, `RisultatoIstante`, `PrevisioneAggregata`);
- `porte.py`: interfacce verso l'infrastruttura (`ICache`, `IConfigurazione`), implementate dall'applicazione Django;
- `servizio_previsioni.py`, `localizzazione/`, `acquisizione/`, `normalizzazione/`, `analisi/`: un'interfaccia e la relativa implementazione per ciascun componente del diagramma dei componenti.

### 3.2 Pattern adottati

- **Adapter (ADR-004):** ogni fonte meteorologica è integrata da un adattatore che estende la classe astratta `AdattatoreMeteo` (`OpenMeteoAdapter`, `MetNorwayAdapter`, `VisualCrossingAdapter`, `WeatherApiAdapter`, `OpenWeatherMapAdapter`). Il metodo `scarica_previsione(lat, lon)` esegue una sola chiamata HTTP e restituisce una `SerieGrezza` per ciascuna variabile, con timestamp in UTC e unità della fonte dichiarata; le conversioni di unità e l'allineamento sulla griglia oraria sono a carico della `Normalizzazione`. L'aggiunta di una nuova fonte richiede solo un nuovo adattatore (RNF-02).
- **Strategy:** il rilevamento delle previsioni anomale è delegato all'interfaccia `IRilevatoreAnomalie`, con implementazioni intercambiabili (`RilevatoreZScore`, `RilevatoreMAD`), così da poter confrontare metodi diversi.

### 3.3 Diagramma dei componenti aggiornato

![Diagramma dei componenti](architecture/component_diagram.png)

Rispetto all'iterazione 0 sono state aggiunte due dipendenze emerse dalla progettazione delle classi:

- `Localizzazione` richiede `ICache`, per memorizzare le risposte del servizio di geocoding (R-05);
- `Acquisizione` richiede `IConfigurazione`, per conoscere le fonti attive, il timeout per fonte e il TTL della cache (NF-01, R-05).

### 3.4 Diagrammi di sequenza

**S-01 — Ricerca e selezione della località (R-01)**

![Diagramma di sequenza S-01](architecture/sequence_diagram_01.png)

**S-02 — Consultazione della previsione aggregata (R-02, R-03, R-04, R-05)**

![Diagramma di sequenza S-02](architecture/sequence_diagram_02.png)

Lo scenario S-02 evidenzia il comportamento in caso di cache valida, il ciclo di acquisizione sulle fonti attive con gestione degli errori e dei timeout, l'allineamento delle serie sulla griglia oraria comune e l'analisi per ciascun istante dell'intervallo.

### 3.5 Decisioni architetturali

| ID | Titolo | Stato |
|---|---|---|
| [ADR-004](adr/ADR-004-contratto-comune-adattatori.md) | Pattern Adapter e contratto comune `SerieGrezza` per le fonti meteorologiche | Accepted |

## 4. Design degli algoritmi

> **[Sezione da completare]** Pseudocodice e analisi della complessità degli algoritmi non banali: allineamento temporale, statistiche aggregate e media pesata, indice di concordanza, rilevamento delle anomalie.

## 5. Implementazione e verifica

> **[Sezione da completare]** Descrizione dell'incremento implementato, test di unità, integrazione/API e accettazione per R-01…R-05, misura della copertura (NF-04), analisi statica con Ruff e Radon, verifica di `docker compose up --build` (NF-03). I report sono archiviati in `/reports` con prefisso `iter1-`.

## 6. Chiusura dell'iterazione

> Stato finale dei requisiti nella roadmap, problemi aperti e attività riportate nel backlog.

## 6.1 Stato finale

| ID | Descrizione sintetica | Priorità | Stato |
|---|---|---|---|
| R-01 | Ricerca località e geocoding (`UC1`) | Must | concluso |
| R-02 | Previsione aggregata su variabile e intervallo temporale (`UC2`) | Must | concluso |
| R-03 | Confronto tabellare e grafico tra le singole fonti (`UC3`) | Must | concluso |
| R-04 | Indice di concordanza e rilevamento delle previsioni anomale (`UC4`) | Must | concluso |
| R-05 | Caching delle risposte e fallback su errori/timeout delle fonti | Should | backlog |
| NF-01 | Prestazioni e tempi di risposta | Must | backlog |
| NF-03 | Portabilità e riproducibilità con Docker Compose | Must | backlog |
| NF-04 | Qualità del codice, complessità e copertura dei test | Must | backlog |
| V-04 | Inizializzazione del progetto Django con dominio disaccoppiato | Must | concluso |
| V-05 | Configurazione della tool chain | Must | concluso |

## 6.2 Decisioni
Le decisioni implementative prese sono:
- Interpolazione dei dati di una fonte con delta tempo di previsione $\delta _t > 1$ tra la previsione $T_t$ e quella $T_{t + \delta _t}$.
 nello specifico per la temperatura e vento un'**interpolazione lineare**, per le precipitazioni un'**interpolazione costante**.

