# Iterazione 3 (finale)

**Progetto:** Weather Aggregator\
**Team:** Algeri Nicola, Bertoli Marco, Fiorentini Davide, Magli Federico\
**Corso:** Progettazione, Algoritmi e Computabilità (a.a. 2026/27)

---

## 1. Obiettivo dell'iterazione

Permettere all'utente di valutare l'affidabilità storica delle fonti: per una località monitorata l'interfaccia web mostra quali servizi si sono dimostrati più precisi nel tempo.

> TODO: completare il documento con la raccolta dello storico (R-10) e il calcolo delle metriche e dei pesi (R-11), sviluppati in anticipo.

## 2. Planning

### 2.1 Requisiti selezionati

| ID | Descrizione sintetica | Priorità | Responsabile | Dipendenze |
|---|---|---|---|---|
| R-12 | Consultazione dell'affidabilità storica delle fonti (`UC5`) | Could | Fiorentini | R-01, R-10, R-11 |

I criteri di accettazione sono riportati in [`requisiti.md`](../iteration-0/requirements/requisiti.md).

### 2.2 Ambito dell'incremento

Pagina `/affidabilita` di sola lettura con la classifica delle fonti per località e variabile: MAE, RMSE, campioni, peso storico e configurato, periodo valutato. Le metriche sono lette dal database: la pagina non interroga le fonti e non le ricalcola.

### 2.3 Rischi

| Rischio | Mitigazione |
|---|---|
| Metriche lette senza sapere a quale periodo si riferiscono | La pagina mostra inizio e fine del periodo valutato, data dell'ultimo aggiornamento e numero di campioni |
| Peso mostrato diverso da quello applicato dal motore | Peso storico e peso configurato mostrati entrambi, con la regola di scelta spiegata nella pagina |

## 3. Design

### 3.1 Componenti

| App / modulo | Contenuto |
|---|---|
| `storico/consultazione.py` | `IConsultazioneAffidabilita` e `ConsultazioneAffidabilita`: classifica delle fonti con metriche, pesi e periodo |
| `infrastruttura/persistenza.py` | `IPersistenza.metriche_affidabilita()` e `RecordAffidabilita`: lettura delle metriche salvate |
| `web/` | Vista e template `/affidabilita`, collegamento dalla pagina della previsione |
| `weather_aggregator/composizione.py` | `costruisci_consultazione_affidabilita()` compone il servizio |

La vista dipende da `IConsultazioneAffidabilita` e non accede ai modelli dello storico. Il dominio non è modificato.

### 3.2 Diagramma dei componenti

![Diagramma dei componenti](architecture/component_diagram.png)

Rispetto all'iterazione 1 `storico` fornisce a `web` l'interfaccia `IConsultazioneAffidabilita`. Il diagramma riporta inoltre le dipendenze di `api` e `gestione` presenti nel codice.

### 3.3 Diagramma di sequenza

**S-04 — Consultazione dell'affidabilità storica (R-12)**

![Diagramma di sequenza S-04](architecture/sequence_diagram_04.png)

### 3.4 Decisioni architetturali

Non sono stati introdotti nuovi ADR.

## 4. Design degli algoritmi

### 4.1 Classifica dell'affidabilità storica

```text
CONSULTA(località, variabile):
    record ← metriche salvate per (località, variabile)
    se la località non è monitorata:   restituisci "non monitorata"
    se record è vuoto:                 restituisci "nessuno storico"
    ordina record per (RMSE, MAE, nome della fonte)
    per ogni r in record:
        riga ← metriche di r, peso storico di r, peso configurato della fonte
    periodo ← [min inizio, max fine] dei record
    restituisci righe, periodo, ultimo aggiornamento
```

La località è riconosciuta dalle coordinate arrotondate a 4 decimali. Il peso storico è assente per le fonti con meno di `CAMPIONI_MINIMI` (24) campioni: restano in classifica e sono segnalate.

**Complessità.** O(*n* log *n*) per l'ordinamento e *n* letture del peso configurato, con *n* = numero di fonti con metriche (al più 5). Il costo non dipende dal numero di previsioni archiviate.

## 5. Implementazione e verifica

### 5.1 Test

| File di test | Test | Oggetto | Requisiti |
|---|---:|---|---|
| `test_vista_affidabilita.py` | 7 | classifica con dati a database, campioni insufficienti, filtro per variabile, storico assente, località non monitorata, parametri non validi | R-12 |

Esito dell'intera suite: **200 test superati**, 2 test `live` esclusi.

### 5.2 Copertura e analisi statica (NF-04)

| Controllo | Comando | Esito | Soglia NF-04 |
|---|---|---|---|
| Copertura del dominio | `pytest --cov` | 99,1% (738 istruzioni, 7 non coperte) | ≥ 80% |
| Copertura complessiva | `pytest --cov` | 97% | — |
| Analisi statica | `ruff check .` | 0 errori | 0 errori |
| Complessità ciclomatica del dominio | `radon cc src/domain -a` | media A (2,66); nessuna funzione oltre B | nessuna funzione ≥ C |

## 6. Chiusura dell'iterazione

### 6.1 Stato finale

| ID | Descrizione sintetica | Priorità | Stato |
|---|---|---|---|
| R-12 | Consultazione dell'affidabilità storica delle fonti (`UC5`) | Could | concluso |

### 6.2 Decisioni

- **Accesso di `web` allo storico** tramite `IConsultazioneAffidabilita`, che legge da `IPersistenza` e `IConfigurazione`.
- **Classifica ordinata per RMSE**, la metrica da cui derivano i pesi storici.
- **Peso storico e peso configurato** mostrati entrambi: la media pesata usa i pesi storici solo se tutte le fonti disponibili ne hanno uno.

### 6.3 Problemi aperti

| Attività | Motivazione | Requisito |
|---|---|---|
| Fonte di osservazioni indipendente | Le osservazioni provengono solo da Visual Crossing, che è quindi valutata anche contro i propri dati. | R-10, R-11 |
| Aggiornamento del diagramma delle classi | Rappresentare le classi di consultazione dello storico. | V-03 |
