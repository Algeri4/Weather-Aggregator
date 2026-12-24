# Gestione del caching: pseudocodice e analisi della complessità

**Weather Aggregator — Iterazione 1, R-05**

Riferimenti: `domain/acquisizione/gestore.py`, `domain/localizzazione/open_meteo_geocoding.py`, `domain/porte.py`, `infrastruttura/cache.py`.

## 1. Voci in cache e TTL

| Voce | Chiave | Valore | TTL (`IConfigurazione`) | Predefinito |
|---|---|---|---|---|
| Previsione di una fonte | `meteo:{fonte}:{lat}:{lon}` (4 decimali) | tre `SerieGrezza` | `ttl_cache_secondi()` | 1800 s |
| Errore di una fonte | stessa chiave della previsione | marcatore di errore | `ttl_errore_secondi()` | 300 s |
| Geocoding | `geo:` + SHA-256 di nome, numero di risultati e lingua | lista di `Localita`, anche vuota | `ttl_geocoding_secondi()` | 86400 s |

La chiave meteo non contiene variabile né intervallo: la risposta di una fonte copre tutte le variabili e l'intero orizzonte scaricato, e l'intervallo viene ritagliato dopo, durante l'allineamento.

## 2. Pseudocodice

### 2.1 Previsione di una fonte

```text
PREVISIONE_FONTE(adattatore, località):
    chiave ← "meteo:" + fonte + lat(4 decimali) + lon(4 decimali)
    voce ← CACHE.leggi(chiave)                  // None se assente o scaduta

    se voce = FONTE_IN_ERRORE: solleva ErroreSorgenteMeteo      // nessuna chiamata HTTP
    se voce ≠ None:            restituisci voce                 // hit

    prova:                                                      // miss
        serie ← adattatore.scarica_previsione(lat, lon)
    se ErroreSorgenteMeteo:
        CACHE.scrivi(chiave, FONTE_IN_ERRORE, ttl_errore)
        rilancia l'errore

    CACHE.scrivi(chiave, serie, ttl_cache)
    restituisci serie
```

`ErroreSorgenteMeteo` comprende errori HTTP (tra cui 429 e 500), timeout, API key mancante e risposte in formato non valido.

### 2.2 Acquisizione con fallback

```text
ACQUISISCI(località, variabile, intervallo):
    serie ← [], non_disponibili ← []

    per ogni fonte in CONFIGURAZIONE.fonti_attive():
        se non esiste un adattatore per la fonte: continua
        prova:
            grezze ← PREVISIONE_FONTE(adattatore, località)
            g ← serie di grezze relativa alla variabile
            se g non esiste: solleva ErroreSorgenteMeteo
            aggiungi NORMALIZZA(g) a serie
        se ErroreSorgenteMeteo o ErroreNormalizzazione:
            aggiungi fonte a non_disponibili

    restituisci (ALLINEA(serie, intervallo), non_disponibili)


OTTIENI_PREVISIONE(località, variabile, intervallo):
    (serie, non_disponibili) ← ACQUISISCI(località, variabile, intervallo)
    utili ← serie con almeno un valore nell'intervallo
    aggiungi a non_disponibili le fonti delle serie senza valori
    se |utili| < 2: solleva ErroreFontiInsufficienti(non_disponibili)
    restituisci ANALIZZA(utili), non_disponibili
```

### 2.3 Geocoding

```text
CERCA(nome):
    query ← nome con gli spazi normalizzati
    se query è vuota: restituisci []
    chiave ← "geo:" + SHA256(minuscolo(query), numero_risultati, lingua)

    voce ← CACHE.leggi(chiave)
    se voce ≠ None: restituisci voce            // anche la lista vuota è un hit

    risultati ← chiamata HTTP al geocoding e mappatura     // in errore: ErroreGeocoding, nessuna scrittura
    CACHE.scrivi(chiave, risultati, ttl_geocoding)
    restituisci risultati
```

## 3. Analisi della complessità

| Simbolo | Significato |
|---|---|
| `f` | fonti attive (≤ 5) |
| `m` | campioni per serie restituiti da una fonte |
| `E` | voci presenti nella tabella di cache |
| `L` | lunghezza del nome cercato |
| `T` | timeout di una fonte (3 s) |

Il backend è `DatabaseCache` di Django: la lettura cerca la riga per chiave primaria, O(log E), e deserializza il valore in tempo proporzionale alla sua dimensione. La scrittura serializza il valore e conta le voci presenti, O(E), per decidere se eliminarne.

| Operazione | Tempo di calcolo | Chiamate HTTP |
|---|---|---|
| Meteo, una fonte, hit | O(log E + m) | 0 |
| Meteo, una fonte, errore in cache | O(log E) | 0 |
| Meteo, una fonte, miss | O(E + m log m) | 1 |
| Meteo, una fonte, errore nuovo | O(E) | 1 (nessuna se manca la API key) |
| Acquisizione, tutte le fonti in hit | O(f · (log E + m)), più l'allineamento | 0 |
| Acquisizione, tutte le fonti in miss | O(f · (E + m log m)), più l'allineamento | f |
| Geocoding, hit | O(L + log E) | 0 |
| Geocoding, miss | O(L + E) | 1 |

Il termine `m log m` è l'ordinamento dei campioni fatto dall'adattatore.

**Tempo di attesa.** Il tempo percepito è dominato dalla rete. Le fonti sono interrogate in sequenza, quindi con tutte le fonti in miss e lente l'attesa cresce come `f · T`, circa 15 s. Finché l'errore resta in cache, una fonte guasta non aggiunge attesa.

**Spazio.** Una voce meteo occupa O(m), una voce di errore O(1). Per `p` località consultate entro il TTL lo spazio è O(p · f · m).

**Limite alle chiamate.** Per una coppia fonte e località, in assenza di richieste concorrenti e di eliminazioni anticipate, si ha al massimo una chiamata ogni 1800 s se la fonte risponde e una ogni 300 s se è in errore.

## 4. Limiti noti

- **Eliminazione anticipata.** `DatabaseCache` conserva per impostazione predefinita 300 voci (`MAX_ENTRIES`). Oltre questa soglia elimina voci anche non scadute.
- **Richieste concorrenti.** Non c'è un blocco sulla chiave: due miss contemporanei producono due chiamate.
- **Visual Crossing.** Con 96 record per chiamata e 1000 record al giorno sono possibili circa 10 chiamate. Una sola località consultata di continuo con TTL di 1800 s può richiederne fino a 48. Superata la quota, la fonte risulta non disponibile.
- **MET Norway.** Gli header `Expires` e `If-Modified-Since` non sono ancora rispettati (TODO nel codice).
