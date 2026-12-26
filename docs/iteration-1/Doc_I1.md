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
| R-05 | Caching delle risposte e fallback su errori/timeout delle fonti | Should | Fiorentini | — |
| NF-01 | Prestazioni e tempi di risposta | Should | Team | R-02, R-05 |
| NF-03 | Portabilità e riproducibilità con Docker Compose | Must | Team | V-05 |
| NF-04 | Qualità del codice, complessità e copertura dei test | Should | Team | V-05 |
| V-04 | Inizializzazione del progetto Django con dominio disaccoppiato | Must | Team | — |
| V-05 | Configurazione della tool chain | Must | Team | V-04 |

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
- **Ports and adapters:** il dominio dichiara le porte `ICache` e `IConfigurazione` in `porte.py`; le implementazioni (`CacheDjango`, `ConfigurazioneDjango`) appartengono all'applicazione Django e sono passate al dominio nella composizione delle dipendenze in `web/views.py`. Il dominio non importa Django (verificato da `test_dominio_indipendente`).

Il pattern **Strategy** per il rilevamento delle anomalie (`IRilevatoreAnomalie` con implementazioni basate su z-score e MAD), previsto nella prima versione del diagramma, non è stato realizzato in questa iterazione: il rilevamento usa un unico criterio a soglia sullo scarto dalla media (§4.4). L'introduzione della Strategy è riportata nel backlog dell'iterazione 2 (§6.3).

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

Notazione: *f* = numero di fonti attive (al più 5); *m* = campioni di una serie restituita da una fonte; *G* = istanti della griglia oraria dell'intervallo (al più 72); *n* = fonti con un valore in un dato istante (*n* ≤ *f*).

Il caching delle risposte e il fallback sulle fonti in errore (R-05) sono descritti, con pseudocodice e analisi della complessità, in [`caching_pseudocodice_complessita.md`](caching_pseudocodice_complessita.md).

### 4.1 Conversione e allineamento temporale (ADR-004)

Ogni adattatore converte la risposta della propria fonte in tre `SerieGrezza` con timestamp in UTC; le precipitazioni cumulate su 3 h (OpenWeatherMap) o 6 h (MET Norway) sono ripartite in parti uguali sulle ore della finestra e marcate come stimate. La `Normalizzazione` converte le unità (m/s → km/h, fattore 3,6) e porta ogni serie sulla griglia oraria dell'intervallo.

```text
ALLINEA_SERIE(serie, griglia):
    noti ← coppie (t, v) di serie con v ≠ None, ordinate per t
    per ogni t in griglia:
        se serie[t] ≠ None:       risultato[t] ← serie[t]
        altrimenti se variabile ∈ {temperatura, vento}:
            risultato[t] ← INTERPOLA(noti, t)            // se ≠ None, t è marcato stimato
        altrimenti:               risultato[t] ← None   // le precipitazioni non si interpolano

INTERPOLA(noti, t):
    (t0, v0) ← ultimo noto con t0 < t;  (t1, v1) ← primo noto con t1 > t
    se uno dei due non esiste o t1 − t0 > 6 h: restituisci None   // nessuna estrapolazione
    restituisci v0 + (v1 − v0) · (t − t0) / (t1 − t0)
```

**Complessità.** La conversione di una fonte richiede O(*m* log *m*) per l'ordinamento dei campioni. `INTERPOLA` scorre linearmente i valori noti, quindi l'allineamento di una serie costa O(*G* · *m*) e quello di tutte le fonti O(*f* · *G* · *m*). Con *G* ≤ 72 il costo è trascurabile rispetto alla latenza di rete; una ricerca binaria sui valori noti lo ridurrebbe a O(*f* · *G* · log *m*).

### 4.2 Statistiche aggregate (R-02)

Per ogni istante della griglia si considerano i valori delle *n* fonti disponibili; le statistiche sono calcolate solo se *n* ≥ 2.

```text
CALCOLA_STATISTICHE(valori, pesi):
    media ← Σ v / n
    mediana ← elemento centrale (o media dei due centrali) dei valori ordinati
    minimo, massimo ← min, max dei valori
    σ ← sqrt( Σ (v − media)² / n )                      // deviazione standard di popolazione
    w_i ← max(peso_i, 0);  W ← Σ w_i
    media_pesata ← Σ w_i · v_i / W   se W > 0,  altrimenti media
```

**Complessità.** O(*n* log *n*) per istante, dominata dall'ordinamento della mediana; O(*G* · *f* log *f*) sull'intero intervallo. In iterazione 1 i pesi sono uniformi (1,0); saranno calcolati dall'errore storico con R-11.

### 4.3 Indice di concordanza (R-04)

L'indice normalizza la deviazione standard σ rispetto a una dispersione di riferimento σ_max = 5,0 (nell'unità della variabile):

IC = max(0, min(1, 1 − σ / σ_max))

IC = 1 indica fonti coincidenti, IC = 0 una dispersione pari o superiore a σ_max. Un istante è segnalato a **bassa concordanza** se IC < 0,65. Il calcolo è O(1) per istante, dato σ già disponibile dalle statistiche.

### 4.4 Rilevamento delle previsioni anomale (R-04)

Una fonte è anomala in un istante se il suo scarto assoluto dalla media supera la soglia configurata per la variabile (`IConfigurazione.soglia_anomalia`, inizialmente 2,0 per tutte le variabili):

```text
RILEVA_ANOMALIE(valori, media, soglia):
    restituisci [ (fonte, v, |v − media|)  per (fonte, v) in valori ordinati per fonte
                  se |v − media| > soglia ]
```

**Complessità.** O(*n* log *n*) per istante.

**Limiti noti del metodo** (verificati dai test di §5.2):

- la media include la fonte anomala, che la sposta verso di sé: con tre fonti a 4, 14 e 4 °C la media è 7,3 °C e, con soglia 2, risultano anomale tutte e tre le fonti;
- con due sole fonti gli scarti dalla media sono sempre uguali e la fonte anomala non è distinguibile;
- soglia e σ_max sono valori assoluti uguali per tutte le variabili, mentre temperatura (°C), precipitazioni (mm) e vento (km/h) hanno scale diverse.

Un criterio basato su mediana e MAD (deviazione assoluta mediana), meno sensibile ai valori estremi, e soglie distinte per variabile sono pianificati per l'iterazione 2 (§6.3).

## 5. Implementazione e verifica

### 5.1 Incremento implementato

| Requisito | Implementazione principale |
|---|---|
| R-01 | `GeocoderOpenMeteo.cerca`; vista `/cerca` con risultati selezionabili |
| R-02 | Adattatori conformi ad ADR-004, `Normalizzatore`, `GestoreAcquisizione`, `MotoreAnalisi`, `ServizioPrevisioni.ottieni_previsione`; vista `/previsione` con scelta di variabile e intervallo |
| R-03 | `web/confronto.py`: tabella e grafico Chart.js dei valori delle singole fonti, con i valori stimati distinti |
| R-04 | `domain/analisi/concordanza.py` (indice di concordanza, anomalie); `web/concordanza.py`: tabella, grafico e indicatori di sintesi |
| R-05 | Cache delle previsioni, degli errori delle fonti e del geocoding su `DatabaseCache` di Django, con TTL da `IConfigurazione` |

La pagina `/previsione` riporta le attribuzioni richieste da ciascuna fonte utilizzata (V-02).

### 5.2 Test

La suite è eseguita con `pytest` (configurazione in `pyproject.toml`); le chiamate HTTP verso le fonti sono simulate con `responses` e le fixture JSON in `tests/fixtures/`. Il test con chiamate reali (`test_api_reali.py`, marcatore `live`) è escluso dall'esecuzione ordinaria e si avvia con `pytest -m live`.

| File di test | Test | Oggetto | Requisiti |
|---|---:|---|---|
| `test_localizzazione.py` | 10 | geocoding: risultati, omonimi, stringa vuota, errori HTTP e timeout, cache | R-01, R-05 |
| `test_vista_ricerca.py` | 5 | vista `/cerca`: risultati, messaggi, errore del servizio esterno | R-01 |
| `test_adattatori_acquisizione.py` | 10 | chiamate HTTP degli adattatori, API key mancante, errori HTTP, risposte malformate | R-02 |
| `test_conversione_adattatori.py` | 9 | conversione in `SerieGrezza`: UTC, `null`, ripartizione delle precipitazioni | R-02 |
| `test_modello.py` | 12 | `IntervalloTemporale` (orizzonte di 72 h, UTC), unità canoniche | R-02 |
| `test_normalizzazione.py` | 8 | conversione di unità, interpolazione, allineamento, valori stimati | R-02 |
| `test_motore_analisi.py` | 7 | statistiche su dati sintetici, media pesata, almeno due fonti | R-02 |
| `test_gestore_acquisizione.py` | 7 | fonti attive, fonti in errore, uso della cache | R-02, R-05 |
| `test_servizio_previsioni.py` | 4 | orchestrazione, fonti insufficienti | R-02 |
| `test_vista_previsione.py` | 9 | test end-to-end con due fonti simulate, cache, parametri non validi | R-02, R-05 |
| `test_confronto.py` | 3 | dati di tabella e grafico del confronto tra fonti | R-03 |
| `test_concordanza.py` | 8 | indice di concordanza, anomalie, casi limite, dati della vista | R-04 |
| `test_cache_fallback.py` | 5 | cache degli errori e fallback sulle fonti residue | R-05 |
| `test_smoke.py` | 2 | avvio di Django, indipendenza del dominio da Django | V-04 |
| **Totale** | **99** | | |

Esito: **99 test superati**, 1 test `live` escluso. Il test `live`, eseguito separatamente con le API key reali (`pytest -m live`), è superato: geocoding di Bergamo e previsioni dalle cinque fonti, ciascuna convertita in tre `SerieGrezza` con timestamp in UTC (report `reports/iter1-live.txt`).

### 5.3 Copertura e analisi statica (NF-04)

| Controllo | Comando | Esito | Soglia NF-04 |
|---|---|---|---|
| Copertura del dominio | `pytest --cov` | 98,7% (597 istruzioni, 8 non coperte) | ≥ 80% |
| Copertura complessiva | `pytest --cov` | 97% | — |
| Analisi statica | `ruff check .` | 0 errori | 0 errori |
| Complessità ciclomatica del dominio | `radon cc src/domain -a` | media A (2,46); massimo B (9) | nessuna funzione ≥ C |

Fuori dal dominio Radon segnala `web/concordanza.py: costruisci_concordanza` con complessità C (19): la funzione prepara insieme righe, grafico e indicatori della vista. NF-04 riguarda il dominio, ma la scomposizione della funzione è riportata nel backlog (§6.3).

Gli stessi controlli sono eseguiti dalla pipeline GitHub Actions (`.github/workflows/ci.yml`) su ogni push e Pull Request verso `main`. I report completi sono archiviati in `/reports` con prefisso `iter1-`.

### 5.4 Verifica manuale e limiti osservati

- La pagina `/previsione` è stata verificata con le cinque fonti reali per la località Scano al Brembo (BG).
- Il sistema è stato avviato con `docker compose up --build` (container `app`, `scheduler` e `db` PostgreSQL); le migrazioni e la tabella della cache sono create all'avvio e le API key sono passate al container `app` dal file `.env` (`env_file` in `docker-compose.yml`), quindi in Docker sono disponibili tutte e cinque le fonti (NF-03).
- Il geocoding restituisce le località abitate presenti in GeoNames, che non sempre coincidono con i nomi dei comuni: Valbrembo (BG) non è restituito, mentre lo è la sua frazione Scano al Brembo.
- Gli orari sono mostrati in UTC, perché `Localita` non contiene il fuso orario della località.

## 6. Chiusura dell'iterazione

> Stato finale dei requisiti nella roadmap, problemi aperti e attività riportate nel backlog.

### 6.1 Stato finale

| ID | Descrizione sintetica | Priorità | Stato |
|---|---|---|---|
| R-01 | Ricerca località e geocoding (`UC1`) | Must | concluso |
| R-02 | Previsione aggregata su variabile e intervallo temporale (`UC2`) | Must | concluso |
| R-03 | Confronto tabellare e grafico tra le singole fonti (`UC3`) | Must | concluso |
| R-04 | Indice di concordanza e rilevamento delle previsioni anomale (`UC4`) | Must | concluso |
| R-05 | Caching delle risposte e fallback su errori/timeout delle fonti | Should | concluso |
| NF-01 | Prestazioni e tempi di risposta | Should | backlog (non verificato, vedi §6.3) |
| NF-03 | Portabilità e riproducibilità con Docker Compose | Must | concluso (§5.4) |
| NF-04 | Qualità del codice, complessità e copertura dei test | Should | concluso (§5.3) |
| V-04 | Inizializzazione del progetto Django con dominio disaccoppiato | Must | concluso |
| V-05 | Configurazione della tool chain | Must | concluso |

### 6.2 Decisioni

- **ADR-004 (Accepted):** gli adattatori restituiscono un formato comune `SerieGrezza`, con timestamp in UTC.
- **Fonti con passo maggiore di un'ora** (OpenWeatherMap 3 h, MET Norway fino a 6 h): **interpolazione lineare** per temperatura e vento tra due valori noti distanti al più 6 h; **ripartizione uniforme** delle precipitazioni cumulate sulle ore della finestra (*P*/3 o *P*/6). I valori ottenuti sono marcati come stimati e distinti nel confronto tra fonti.
- **Soglia di anomalia** spostata nella porta `IConfigurazione` e resa dipendente dalla variabile (`SOGLIE_ANOMALIA` in `settings.py`), con valore iniziale 2,0 per tutte le variabili.

### 6.3 Attività riportate nel backlog

| Attività | Motivazione | Requisito |
|---|---|---|
| Interrogazione delle fonti in parallelo | Le fonti sono interrogate in sequenza: con tutte le fonti lente l'attesa raggiunge *f* · 3 s ≈ 15 s, oltre il limite di 5 s di NF-01. I tempi di risposta non sono ancora stati misurati. | NF-01 |
| Verifica di `docker compose up --build` su un clone pulito e passaggio delle API key al container `app` | Il file `.env` non è copiato nell'immagine e il container non riceve le chiavi: in Docker sono disponibili solo Open-Meteo e MET Norway. | NF-03, NF-02 |
| Rilevamento delle anomalie con Strategy (z-score, mediana e MAD) e soglie per variabile | Limiti del criterio basato sulla media (§4.4). | R-04, R-07 |
| Scomposizione di `costruisci_concordanza` | Complessità ciclomatica C (19). | NF-04 |
| Fuso orario della località in `Localita` | Mostrare gli orari nell'ora locale invece che in UTC. | R-01, R-02 |

