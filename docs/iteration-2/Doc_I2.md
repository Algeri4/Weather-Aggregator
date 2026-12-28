# Iterazione 2 (intermedia)

**Progetto:** Weather Aggregator\
**Team:** Algeri Nicola, Bertoli Marco, Fiorentini Davide, Magli Federico\
**Corso:** Progettazione, Algoritmi e Computabilità (a.a. 2026/27)

---

## 1. Obiettivo dell'iterazione

Estendere l'incremento dell'iterazione 1 con le funzioni di amministrazione e di integrazione verso l'esterno: l'amministratore configura le fonti meteorologiche e i parametri del motore di analisi da Django Admin, senza modificare il codice; le applicazioni client esterne ottengono la previsione aggregata tramite un'API REST protetta da API key.

L'iterazione comprende inoltre i requisiti non funzionali sui tempi di risposta (NF-01, rinviato dall'iterazione 1) e sulla gestione dei segreti (NF-02).

## 2. Planning

### 2.1 Requisiti selezionati

| ID | Descrizione sintetica | Priorità | Responsabile | Dipendenze |
|---|---|---|---|---|
| R-06 | Gestione e configurazione delle fonti meteorologiche (`UC8`) | Should | Algeri | R-02 |
| R-07 | Configurazione dei parametri del motore di analisi (`UC9`) | Should | Bertoli | R-04, R-06 |
| R-08 | Esposizione della previsione aggregata tramite API REST (`UC6`) | Should | Fiorentini | R-01, R-02, R-04 |
| R-09 | Autenticazione e gestione delle credenziali dei client API esterni (`UC7`) | Should | Magli | R-08 |
| NF-01 | Prestazioni e tempi di risposta | Should | Magli | R-02, R-05 |
| NF-02 | Gestione sicura delle API key | Must | Magli | R-06, R-08, R-09 |

I criteri di accettazione di ciascun requisito sono riportati in [`requisiti.md`](../iteration-0/requirements/requisiti.md) e nella [roadmap dei requisiti](https://docs.google.com/spreadsheets/d/10ADHtKi5Zg1J3i9NpSl39cSRpWYiTWRaKsadT5ev3OQ/edit?usp=sharing).

### 2.2 Ambito dell'incremento

- **Configurazione da Django Admin:** fonti meteorologiche (attivazione, endpoint, timeout, peso, attribuzione) e parametri del motore di analisi (passo della griglia, metodo di aggregazione, soglie di anomalia, TTL della cache).
- **API REST:** un unico endpoint di sola lettura, `GET /api/v1/forecast/`, con le stesse variabili e lo stesso orizzonte di 72 ore dell'interfaccia web.
- **Attività riprese dal backlog dell'iterazione 1** (Doc_I1 §6.3): interrogazione delle fonti in parallelo (NF-01) e soglie di anomalia distinte per variabile (R-07).

### 2.3 Rischi

| Rischio | Mitigazione |
|---|---|
| Configurazione errata inserita dall'amministratore | Validazione dei valori ammessi nei modelli (timeout ≤ 3 s, peso ≥ 0, soglie > 0, passo in {1, 2, 3, 6} h, TTL entro intervalli definiti) |
| Database senza configurazione (prima installazione, test) | Fonti predefinite e parametri iniziali creati dalle migrazioni; in assenza di righe, valori di `settings.py` |
| Dati in cache non più coerenti dopo una modifica delle fonti | Svuotamento della cache al salvataggio o all'eliminazione di una fonte da Django Admin |
| Somma dei tempi di attesa delle fonti oltre i 5 s di NF-01 | Download delle fonti in parallelo e timeout per fonte limitato a 3 s |
| Esposizione delle API key dei client | Memorizzazione del solo hash SHA-256; chiave in chiaro mostrata una sola volta alla creazione o alla rotazione (NF-02) |

## 3. Design

### 3.1 Modifiche al modello del dominio

Il dominio (`src/domain/`) mantiene la struttura dell'iterazione 1 ([diagramma delle classi](../iteration-1/architecture/class_diagram.png)); le modifiche riguardano R-07 e NF-01:

- `modello.py`: `IntervalloTemporale.istanti(passo_ore)` genera la griglia con passo di 1, 2, 3 o 6 ore; l'enumerazione `MetodoAggregazione` (media, mediana, media pesata) e `Statistiche.valore(metodo)` restituiscono il valore aggregato principale; `PrevisioneAggregata` riporta il passo e il metodo usati;
- `porte.py`: `IConfigurazione` espone `passo_griglia_ore()`, `metodo_aggregazione()`, `endpoint_fonte()`, `timeout_per_fonte()` e `attribuzione_fonte()`, con valori predefiniti, così che le implementazioni esistenti restino valide;
- `normalizzazione/normalizzatore.py`: `allinea(serie, intervallo, passo_ore)` ricampiona le serie sul passo configurato (§4.1);
- `acquisizione/gestore.py`: `GestoreAcquisizione` scarica le fonti in parallelo (§4.2).

Il dominio continua a non importare Django (`test_dominio_indipendente`).

### 3.2 Applicazione Django

| App / modulo | Contenuto | Requisito |
|---|---|---|
| `gestione/models.py` | `FonteMeteo` (una riga per fonte); `ParametriAnalisi` (riga unica); `ApiKeyClient` (credenziali dei client) | R-06, R-07, R-09 |
| `gestione/admin.py` | Pagine di Django Admin per i tre modelli, con le azioni di revoca e rotazione delle API key | R-06, R-07, R-09 |
| `gestione/configurazione.py` | `ConfigurazioneDjango`: implementazione di `IConfigurazione` che legge i modelli, con i valori di `settings.py` come riserva | R-06, R-07 |
| `gestione/autenticazione.py` | `IAutenticazione` e `AutenticazioneApiKeyDjango`: validazione dell'header `X-API-Key` | R-09, NF-02 |
| `api/` | Lettura e validazione dei parametri, serializzazione JSON, vista `/api/v1/forecast/` | R-08 |
| `weather_aggregator/composizione.py` | Composizione delle dipendenze del dominio, condivisa da `web` e `api` (nell'iterazione 1 era in `web/views.py`) | R-06, R-08 |

### 3.3 Pattern adottati

- **Ports and adapters:** `ConfigurazioneDjango` resta l'unica implementazione di `IConfigurazione`; il dominio legge la configurazione da Django Admin senza conoscerne la provenienza. Allo stesso modo la vista `api` dipende dall'interfaccia `IAutenticazione` e non dal modello `ApiKeyClient`.
- **Singleton su database:** `ParametriAnalisi` ha una sola riga (chiave primaria forzata a 1 nel salvataggio); Django Admin non consente di aggiungerne altre né di eliminarla.
- **Composition root:** `costruisci_servizio()` e `costruisci_servizio_ricerca()` in `composizione.py` creano adattatori, cache e configurazione in un solo punto, usato sia dall'interfaccia web sia dall'API.

Il pattern **Strategy** per il rilevamento delle anomalie, riportato nel backlog dell'iterazione 1, non è stato realizzato: R-07 ha introdotto soglie distinte per variabile, ma il criterio resta quello a soglia sullo scarto dalla media (Doc_I1 §4.4). L'attività resta nel backlog (§6.3).

### 3.4 Diagrammi di sequenza

**S-03 — Interrogazione dell'API REST (R-08)**

![Diagramma di sequenza S-03](architecture/sequence_diagram_03.png)

Il diagramma descrive la validazione dei parametri, la risoluzione della località e il calcolo della previsione per ciascuna località candidata. La verifica dell'API key (R-09), eseguita prima della lettura dei parametri, non è ancora rappresentata (§6.3).

### 3.5 Decisioni architetturali

In questa iterazione non sono stati introdotti nuovi ADR. Il contratto comune degli adattatori ([ADR-004](../iteration-1/adr/ADR-004-contratto-comune-adattatori.md)) è rimasto invariato: il ricampionamento sul passo configurato avviene dopo l'allineamento orario e ne mantiene la convenzione sulle precipitazioni. Le decisioni prese durante l'iterazione sono riportate in §6.2.

## 4. Design degli algoritmi

Notazione: *f* = numero di fonti attive (al più 5); *G* = istanti della griglia dell'intervallo; *p* = passo della griglia in ore (1, 2, 3 o 6); *L_i* = tempo di risposta della fonte *i*.

### 4.1 Ricampionamento sul passo configurato (R-07)

Con passo *p* > 1 ogni serie è prima allineata sulle ore necessarie (Doc_I1 §4.1) e poi ricampionata sugli istanti della griglia, distanziati di *p* ore.

```text
RICAMPIONA(oraria, griglia, p):
    per ogni t in griglia:
        se variabile = precipitazioni:
            ore ← { t − k·1 h : k = 0, …, p − 1 }      // copre l'intervallo [t − p, t)
            risultato[t] ← Σ oraria[h] per h in ore     se nessun oraria[h] = None
                           None                          altrimenti
            t è stimato se almeno un'ora sommata è stimata
        altrimenti:                                      // temperatura e vento
            risultato[t] ← oraria[t]                     // campionamento nell'istante
```

Le precipitazioni restano quantità cumulate coerenti con la convenzione dell'ADR-004, in cui il valore orario all'istante *t* si riferisce a [t − 1 h, t). Il valore è `None` se manca anche una sola ora, per non sottostimare la quantità.

**Complessità.** O(*G* · *p*) per serie, O(*f* · *G* · *p*) per tutte le fonti; il numero di ore da allineare resta al più l'orizzonte di 72 ore, quindi il costo dell'allineamento non aumenta rispetto all'iterazione 1.

### 4.2 Acquisizione delle fonti in parallelo (NF-01)

```text
PREVISIONI_FONTI(adattatori, località):
    per ogni fonte a:                                   // thread principale
        se cache contiene a: risultato[a] ← dato in cache (o errore recente)
        altrimenti:          aggiungi a a da_scaricare
    in parallelo, un thread per ogni a in da_scaricare:
        esito[a] ← a.scarica_previsione(località)       // errore restituito, non sollevato
    per ogni a in da_scaricare:                         // thread principale
        scrivi esito[a] in cache (TTL ordinario o TTL di errore)
        risultato[a] ← esito[a]
    restituisci risultato nell'ordine delle fonti attive
```

Letture e scritture della cache restano nel thread principale, perché la cache di Django è salvata su database; nei thread si eseguono solo le chiamate HTTP. Ogni errore di una fonte è restituito come valore, così da escludere la sola fonte guasta (R-05).

**Complessità temporale dell'attesa.** Con l'interrogazione sequenziale dell'iterazione 1 l'attesa era Σ *L_i*, fino a *f* · 3 s ≈ 15 s; con l'interrogazione in parallelo diventa max *L_i* ≤ 3 s, perché ogni adattatore è interrotto dal proprio timeout. Il lavoro complessivo resta O(*f*) chiamate.

### 4.3 Validazione delle API key (R-09, NF-02)

```text
VALIDA_CHIAVE(chiave):
    se chiave assente o vuota:          restituisci 401 api_key_mancante
    h ← SHA-256(chiave)
    record ← ApiKeyClient con chiave_hash = h          // indice univoco
    se record assente:                  restituisci 401 api_key_non_valida
    se record revocato o non attivo:    restituisci 403 api_key_revocata
    se record scaduto:                  restituisci 403 api_key_scaduta
    aggiorna ultimo_utilizzo_il;        restituisci autorizzato
```

Le chiavi sono generate con `secrets.token_urlsafe(32)` (256 bit casuali) e salvate solo come hash SHA-256, insieme a un prefisso non segreto che consente all'amministratore di riconoscerle. Poiché la chiave è casuale e di lunghezza elevata, un hash veloce senza sale è sufficiente: a differenza delle password, non è esposta ad attacchi a dizionario. Il confronto finale usa `hmac.compare_digest`.

**Complessità.** O(1) rispetto al numero di chiavi, grazie all'indice univoco su `chiave_hash`.

## 5. Implementazione e verifica

### 5.1 Incremento implementato

| Requisito | Implementazione principale |
|---|---|
| R-06 | Modello `FonteMeteo` e pagina di Django Admin; migrazione con le cinque fonti predefinite; `ConfigurazioneDjango` legge fonti attive, endpoint, timeout, pesi e attribuzioni; la cache è svuotata a ogni modifica di una fonte |
| R-07 | Modello `ParametriAnalisi` (riga unica) con validazione dei valori ammessi; ricampionamento sul passo configurato; valore principale secondo il metodo di aggregazione scelto; soglie di anomalia per variabile; TTL della cache, degli errori e del geocoding |
| R-08 | `GET /api/v1/forecast/` con località per nome o per coordinate, risposta JSON versionata ed errori 400, 404, 405 e 503, documentati in [`api.md`](api.md) |
| R-09 | Modello `ApiKeyClient`; creazione, rotazione e revoca da Django Admin; scadenza opzionale; header `X-API-Key`; risposte 401 (chiave mancante o non valida) e 403 (chiave revocata o scaduta) |
| NF-01 | Download delle fonti in parallelo; timeout per fonte non superiore a 3 s, imposto dalla validazione di `FonteMeteo` |
| NF-02 | API key delle fonti solo nel file `.env`, escluso da Git (versionato solo `.env.example`); API key dei client salvate solo come hash; chiave in chiaro mostrata all'amministratore una sola volta |

Sono state inoltre aggiornate le pagine web: modello di pagina comune (`base.html`) con icone delle variabili, valori dell'ora corrente accanto al nome della località (calcolati con il metodo di aggregazione configurato), suggerimenti di ricerca nella testata (al più tre località) e collegamento a Django Admin.

### 5.2 Test

Le modalità di esecuzione sono invariate rispetto all'iterazione 1 (Doc_I1 §5.2). La tabella riporta i file di test nuovi o modificati in questa iterazione.

| File di test | Test | Oggetto | Requisiti |
|---|---:|---|---|
| `test_configurazione_fonti.py` | 10 | migrazione delle fonti predefinite, validazione, lettura dal database, valori predefiniti, Django Admin e svuotamento della cache | R-06 |
| `test_parametri_analisi.py` | 21 | riga unica, valori fuori dai limiti, metodo di aggregazione, passo della griglia, precipitazioni cumulate, soglie, Django Admin | R-07 |
| `test_api_previsione.py` | 21 | risposte 200, 404, 405 e 503, fallimento parziale, 13 casi di parametri non validi (400) | R-08 |
| `test_autenticazione_api.py` | 5 | chiave mancante o non valida (401), revocata o scaduta (403), rotazione | R-09, NF-02 |
| `test_gestore_acquisizione.py` | 9 (+2) | download in parallelo, errore di una fonte durante il download parallelo | NF-01, R-05 |
| `test_prestazioni.py` | 2 | 20 richieste con dati in cache, timeout massimo di una fonte | NF-01 |
| `test_attuali.py` | 2 | valori dell'ora corrente, fonti insufficienti | R-02 |
| `test_modello.py` | 15 (+3) | intervalli dell'API entro l'orizzonte di 72 ore, estremi non orari | R-08 |
| `test_vista_ricerca.py` | 6 (+1) | collegamento a Django Admin e richiesta di accesso | R-06 |
| **Totale della suite** | **174** | | |

Il totale comprende gli 8 test di `test_raccolta_storico.py`, relativi alla raccolta dello storico (R-10), sviluppata in anticipo rispetto all'iterazione 3 e documentata nella prossima iterazione.

Esito: **174 test superati**, 2 test `live` esclusi. I test `live`, eseguiti separatamente con le API key reali (`pytest -m live`), sono superati (report `reports/iter2-live.txt`): oltre al flusso completo dell'iterazione 1, `test_api_reali_parametri.py` verifica con le cinque fonti reali una previsione con passo di 3 ore e metodo mediana.

### 5.3 Copertura e analisi statica (NF-04)

| Controllo | Comando | Esito | Soglia NF-04 |
|---|---|---|---|
| Copertura del dominio | `pytest --cov` | 99,0% (702 istruzioni, 7 non coperte) | ≥ 80% |
| Copertura complessiva | `pytest --cov` | 96% | — |
| Analisi statica | `ruff check .` | 0 errori | 0 errori |
| Complessità ciclomatica del dominio | `radon cc src/domain -a` | media A (2,58); massimo B (10) | nessuna funzione ≥ C |

Fuori dal dominio Radon segnala ancora `web/concordanza.py: costruisci_concordanza` con complessità C (19), già rilevata nell'iterazione 1 e non modificata (§6.3).

I report completi sono archiviati in `/reports` con prefisso `iter2-`.

### 5.4 Verifica dei tempi di risposta (NF-01)

- **Dati in cache:** `test_prestazioni.py` esegue 20 richieste consecutive alla pagina `/previsione` dopo una prima richiesta che riempie la cache, e verifica che il tempo medio non superi 500 ms e che le fonti siano interrogate una sola volta. Nell'ambiente di sviluppo il tempo medio misurato è di circa 20 ms.
- **Interrogazione delle fonti:** `test_gestore_acquisizione.py` simula cinque fonti con 0,3 s di attesa ciascuna e verifica che l'acquisizione termini in meno di 1 s (in sequenza sarebbero 1,5 s). Il timeout di ciascuna fonte è al più 3 s, quindi l'attesa complessiva non dipende dal numero di fonti.
- **Limite della verifica:** il tempo totale con le API reali non è stato misurato in modo sistematico, perché dipende dalla rete e dai servizi esterni; i test `live` verificano la correttezza dei dati, non la latenza.

## 6. Chiusura dell'iterazione

> Stato finale dei requisiti nella roadmap, problemi aperti e attività riportate nel backlog.

### 6.1 Stato finale

| ID | Descrizione sintetica | Priorità | Stato |
|---|---|---|---|
| R-06 | Gestione e configurazione delle fonti meteorologiche (`UC8`) | Should | concluso |
| R-07 | Configurazione dei parametri del motore di analisi (`UC9`) | Should | concluso |
| R-08 | Esposizione della previsione aggregata tramite API REST (`UC6`) | Should | concluso |
| R-09 | Autenticazione e gestione delle credenziali dei client API esterni (`UC7`) | Should | concluso |
| NF-01 | Prestazioni e tempi di risposta | Should | concluso (§5.4) |
| NF-02 | Gestione sicura delle API key | Must | concluso |

### 6.2 Decisioni

- **Configurazione nel database con riserva in `settings.py`:** se le tabelle sono vuote si usano i valori di `settings.py`; se invece tutte le fonti sono disattivate, il sistema non ricade sulle fonti predefinite.
- **Passo della griglia:** temperatura e vento sono campionati negli istanti della griglia; le precipitazioni sono sommate sulle ore del passo, sull'intervallo [t − *p*, t) (§4.1).
- **Metodo di aggregazione predefinito:** media, come nell'iterazione 1; tutte le statistiche restano calcolate e mostrate.
- **Interrogazione delle fonti in parallelo**, con la cache gestita solo dal thread principale (§4.2).
- **API REST versionata** (`/api/v1/`), con formato di errore comune e una risposta per ciascuna località candidata: l'errore di una località non esclude le altre.
- **API key dei client** salvate come hash SHA-256 con prefisso visibile, trasmesse nell'header `X-API-Key`; 401 per chiave mancante o non valida, 403 per chiave revocata o scaduta.

### 6.3 Attività riportate nel backlog

| Attività | Motivazione | Requisito |
|---|---|---|
| Rilevamento delle anomalie con Strategy (z-score, mediana e MAD) | Limiti del criterio basato sulla media (Doc_I1 §4.4), non risolti dalle soglie per variabile. | R-04, R-07 |
| Scomposizione di `costruisci_concordanza` | Complessità ciclomatica C (19). | NF-04 |
| Fuso orario della località in `Localita` | Gli orari sono ancora mostrati in UTC. | R-01, R-02 |
| Aggiornamento dei diagrammi delle classi, dei componenti e di S-03 | Rappresentare i modelli di `gestione`, l'app `api` e la verifica dell'API key. | V-03 |
| Gestione degli header `Expires` e `If-Modified-Since` di MET Norway | Richiesta dai termini d'uso della fonte; segnata come TODO nel codice. | V-02 |
