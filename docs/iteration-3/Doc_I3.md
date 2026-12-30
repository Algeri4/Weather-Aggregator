# Iterazione 3 (finale)

**Progetto:** Weather Aggregator\
**Team:** Algeri Nicola, Bertoli Marco, Fiorentini Davide, Magli Federico\
**Corso:** Progettazione, Algoritmi e Computabilità (a.a. 2026/27)

---

## 1. Obiettivo dell'iterazione

Realizzare l'estensione prevista dalla proposta di progetto: costruire uno storico di previsioni e osservazioni per le località monitorate (R-10), misurare l'errore di ciascuna fonte e usarlo per i pesi della media pesata (R-11), mostrare all'utente quali servizi si sono dimostrati più precisi nel tempo (R-12).

R-10 e R-11 sono stati sviluppati in anticipo, al termine dell'iterazione 2; i test di R-10 sono già compresi nel totale riportato in Doc_I2 §5.2.

## 2. Planning

### 2.1 Requisiti selezionati

| ID | Descrizione sintetica | Priorità | Responsabile | Dipendenze |
|---|---|---|---|---|
| R-10 | Raccolta e archiviazione periodica di previsioni e osservazioni (`UC10`) | Could | Algeri | R-02, R-06 |
| R-11 | Metriche di errore storico e aggiornamento dei pesi delle fonti (`UC11`) | Could | Bertoli | R-02, R-10 |
| R-12 | Consultazione dell'affidabilità storica delle fonti (`UC5`) | Could | Fiorentini | R-01, R-10, R-11 |

I criteri di accettazione sono riportati in [`requisiti.md`](../iteration-0/requirements/requisiti.md).

### 2.2 Ambito dell'incremento

- **R-10:** comando `raccogli_storico`, eseguito ogni 6 ore dal container `scheduler`, che archivia per ogni località monitorata le previsioni di tutte le fonti attive e le osservazioni di Visual Crossing.
- **R-11:** comando `aggiorna_affidabilita`, eseguito dallo scheduler dopo la raccolta, che calcola MAE, RMSE e pesi per fonte, località e variabile; la media pesata usa questi pesi per le località monitorate.
- **R-12:** pagina `/affidabilita` di sola lettura con la classifica delle fonti per località e variabile: MAE, RMSE, campioni, peso storico e configurato, periodo valutato. Le metriche sono lette dal database: la pagina non interroga le fonti e non le ricalcola.

Le località da monitorare sono gestite dall'amministratore in Django Admin (*Località monitorate*).

### 2.3 Rischi

| Rischio | Mitigazione |
|---|---|
| Metriche lette senza sapere a quale periodo si riferiscono | La pagina mostra inizio e fine del periodo valutato, data dell'ultimo aggiornamento e numero di campioni |
| Peso mostrato diverso da quello applicato dal motore | Peso storico e peso configurato mostrati entrambi, con la regola di scelta spiegata nella pagina |
| Record duplicati a ogni esecuzione dello scheduler | Vincoli di unicità su previsioni (località, fonte, variabile, emissione, validità) e osservazioni (località, fonte, variabile, validità) |
| Storico assente o troppo breve (cold start) | Peso storico solo con almeno 24 coppie; altrimenti la media pesata usa i pesi configurati |
| Unica fonte di osservazioni (Visual Crossing) | Limite dichiarato (§6.3): la previsione di Visual Crossing è confrontata con i dati dello stesso servizio |
| Località cercata con coordinate diverse da quella monitorata | Le località monitorate compaiono nei risultati di ricerca con le loro coordinate esatte |

## 3. Design

### 3.1 Componenti

| App / modulo | Contenuto | Requisito |
|---|---|---|
| `infrastruttura/models.py` | `LocalitaMonitorata`, `PrevisioneStorica`, `OsservazioneStorica`, `MetricaAffidabilita` | R-10, R-11 |
| `infrastruttura/persistenza.py` | `IPersistenza` e `PersistenzaDjango`: salvataggio senza duplicati, coppie (previsto, osservato), metriche | R-10, R-11, R-12 |
| `storico/servizio.py` e comando `raccogli_storico` | `ServizioRaccoltaStorico`: raccolta, normalizzazione e archiviazione | R-10 |
| `domain/analisi/affidabilita.py` | Funzioni pure `calcola_metriche` (MAE, RMSE) e `calcola_pesi` | R-11 |
| `storico/affidabilita.py` e comando `aggiorna_affidabilita` | `ServizioAffidabilita`: ricalcolo per località e variabile sugli ultimi 30 giorni | R-11 |
| `gestione/configurazione.py` | `ConfigurazioneDjango.pesi_storici()`: pesi della località letti da `MetricaAffidabilita` | R-11 |
| `infrastruttura/localita.py` | `RicercaConLocalitaMonitorate`: località monitorate prima dei risultati del geocoding | R-11 |
| `storico/consultazione.py` | `IConsultazioneAffidabilita` e `ConsultazioneAffidabilita`: classifica delle fonti con metriche, pesi e periodo | R-12 |
| `web/` | Vista e template `/affidabilita`, collegamento dalla pagina della previsione | R-12 |
| `weather_aggregator/composizione.py` | Composizione dei servizi di raccolta, ricalcolo e consultazione | R-10, R-11, R-12 |

La vista dipende da `IConsultazioneAffidabilita` e non accede ai modelli dello storico.

Nel dominio R-11 aggiunge il modulo `analisi/affidabilita.py` e il metodo non astratto `IConfigurazione.pesi_storici(localita, variabile)`, che restituisce un dizionario vuoto per impostazione predefinita; `IAnalisi.analizza` riceve la località come parametro opzionale. Il dominio continua a non importare Django.

### 3.2 Diagramma dei componenti

![Diagramma dei componenti](architecture/component_diagram.png)

Rispetto all'iterazione 1 `storico` fornisce a `web` l'interfaccia `IConsultazioneAffidabilita`. Il diagramma riporta inoltre le dipendenze di `api` e `gestione` presenti nel codice.

### 3.3 Diagramma di sequenza

**S-04 — Consultazione dell'affidabilità storica (R-12)**

![Diagramma di sequenza S-04](architecture/sequence_diagram_04.png)

### 3.4 Decisioni architetturali

Non sono stati introdotti nuovi ADR. Lo storico conserva le serie già normalizzate secondo il contratto comune degli adattatori ([ADR-004](../iteration-1/adr/ADR-004-contratto-comune-adattatori.md)): timestamp in UTC e unità uniformi, così previsioni e osservazioni di fonti diverse sono direttamente confrontabili.

## 4. Design degli algoritmi

Notazione: *L* = località monitorate attive; *f* = fonti attive (al più 5); *V* = variabili (3); *H* = istanti per fonte e variabile in una risposta (al più 72 previsioni); *n* = coppie (previsto, osservato) di una fonte nel periodo valutato.

### 4.1 Raccolta dello storico (R-10)

```text
RACCOGLI(adesso):
    emissione ← adesso arrotondato all'ora intera (UTC)
    per ogni località in località monitorate attive:
        per ogni fonte attiva:
            scarica la risposta della fonte                // Visual Crossing: una sola chiamata
            separa previsioni ('fcst') e osservazioni ('obs') se la fonte è Visual Crossing
            normalizza le serie (ADR-004)
            salva le previsioni con validità in [emissione, emissione + 72 h)
                senza duplicare (località, fonte, variabile, emissione, validità)
            salva o aggiorna le osservazioni (località, fonte, variabile, validità)
            in caso di errore della fonte: registra l'errore e prosegui con le altre
```

L'emissione arrotondata all'ora rende l'esecuzione idempotente: due esecuzioni nella stessa ora non creano nuovi record.

**Complessità.** O(*L* · *f*) chiamate HTTP e O(*L* · *f* · *V* · *H*) record elaborati per esecuzione.

### 4.2 Metriche di errore e pesi (R-11)

```text
AGGIORNA_AFFIDABILITÀ(adesso):
    periodo ← [adesso − 30 giorni, adesso)
    per ogni località monitorata attiva, per ogni variabile:
        osservato[t] ← media delle osservazioni nell'istante t del periodo
        per ogni previsione archiviata (fonte, t, valore) con t in osservato:
            aggiungi (valore, osservato[t]) alle coppie della fonte
        per ogni fonte con coppie:
            MAE  ← (1/n) Σ |p − o|
            RMSE ← √((1/n) Σ (p − o)²)
        valide ← fonti con n ≥ 24
        se qualche fonte valida ha RMSE = 0:  peso diviso in parti uguali tra queste fonti
        altrimenti:                           w_i ← (1/RMSE_i²) / Σ_j (1/RMSE_j²)
        sostituisci le metriche salvate della località e della variabile
```

Si confrontano tutte le previsioni archiviate per un istante, emesse con anticipi diversi: l'errore misura quindi la qualità media della fonte sull'intero orizzonte di 72 ore. Il peso inversamente proporzionale all'errore quadratico medio corrisponde alla pesatura inversa alla varianza: a parità di altre condizioni, una fonte con errore dimezzato pesa quattro volte tanto.

Nella previsione, il Motore di analisi usa i pesi storici se la località è monitorata e se coprono tutte le fonti delle serie disponibili; altrimenti usa i pesi configurati in Django Admin. I due tipi di peso non sono mescolati, perché hanno scale diverse.

**Complessità.** O(*n*) per fonte per le metriche e O(*f*) per i pesi; per esecuzione O(*L* · *V* · *N*), con *N* record dello storico nel periodo, letti con due interrogazioni per località e variabile.

### 4.3 Classifica dell'affidabilità storica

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
| `test_raccolta_storico.py` | 8 | separazione di previsioni e osservazioni, salvataggio normalizzato, idempotenza, aggiornamento senza duplicati, fonte in errore, comando | R-10 |
| `test_affidabilita.py` | 15 | MAE e RMSE su valori noti, normalizzazione dei pesi, campioni insufficienti, RMSE nullo, uso dei pesi nel Motore di analisi, ricalcolo dallo storico, finestra di 30 giorni, comando | R-11 |
| `test_ricerca_monitorate.py` | 4 | località monitorate nella ricerca, assenza di duplicati, geocoding non disponibile, località disattivate | R-11 |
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
| R-10 | Raccolta e archiviazione periodica di previsioni e osservazioni (`UC10`) | Could | concluso |
| R-11 | Metriche di errore storico e aggiornamento dei pesi delle fonti (`UC11`) | Could | concluso |
| R-12 | Consultazione dell'affidabilità storica delle fonti (`UC5`) | Could | concluso |

Con questa iterazione tutti i requisiti della roadmap risultano conclusi.

### 6.2 Decisioni

- **Storico normalizzato:** previsioni e osservazioni sono salvate già normalizzate (ADR-004), con emissione arrotondata all'ora per rendere idempotente la raccolta.
- **Periodo di 30 giorni e almeno 24 coppie** per assegnare un peso storico a una fonte; sotto la soglia la fonte resta in classifica senza peso.
- **Pesi proporzionali a 1/RMSE²**, normalizzati a somma 1 per località e variabile.
- **Pesi storici solo se coprono tutte le fonti disponibili**, altrimenti pesi configurati.
- **Località monitorate nella ricerca**, con le loro coordinate, così la previsione può usarne i pesi storici.
- **Accesso di `web` allo storico** tramite `IConsultazioneAffidabilita`, che legge da `IPersistenza` e `IConfigurazione`.
- **Classifica ordinata per RMSE**, la metrica da cui derivano i pesi storici.
- **Peso storico e peso configurato** mostrati entrambi: la media pesata usa i pesi storici solo se tutte le fonti disponibili ne hanno uno.

### 6.3 Problemi aperti

Essendo l'iterazione finale, la tabella raccoglie anche le attività rinviate dalle iterazioni precedenti (Doc_I2 §6.3) e non realizzate.

| Attività | Motivazione | Requisito |
|---|---|---|
| Fonte di osservazioni indipendente | Le osservazioni provengono solo da Visual Crossing, che è quindi valutata anche contro i propri dati e risulta probabilmente favorita. | R-10, R-11 |
| Aggiornamento del diagramma delle classi | Rappresentare i modelli di `gestione` e dello storico e le classi di consultazione. | V-03 |
| Aggiornamento del diagramma S-03 | Rappresentare la verifica dell'API key (R-09). | V-03 |
| Rilevamento delle anomalie con Strategy (z-score, mediana e MAD) | Limiti del criterio basato sulla media (Doc_I1 §4.4). | R-04, R-07 |
| Scomposizione di `costruisci_concordanza` | Complessità ciclomatica C (19), fuori dal dominio. | NF-04 |
| Fuso orario della località | Gli orari sono mostrati in UTC. | R-01, R-02 |
| Gestione degli header `Expires` e `If-Modified-Since` di MET Norway | Richiesta dai termini d'uso della fonte. | V-02 |
