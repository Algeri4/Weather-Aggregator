# API REST: previsione aggregata (R-08)

`GET /api/v1/forecast/` restituisce previsione aggregata, indice di concordanza e anomalie di una variabile.

## Autenticazione (R-09)

Ogni richiesta deve contenere l'API key del client nell'header `X-API-Key`:

```text
X-API-Key: <chiave fornita dall'amministratore>
```

Le chiavi sono create, ruotate e revocate dall'amministratore in Django Admin (*API key client*). La chiave in chiaro è mostrata una sola volta, alla creazione o alla rotazione; nel database è salvato solo il suo hash SHA-256 (NF-02).

## Parametri

| Parametro | Obbligatorio | Descrizione |
|---|---|---|
| `nome` | in alternativa a `lat`, `lon` | Nome della località |
| `lat`, `lon` | in alternativa a `nome` | Coordinate in gradi decimali |
| `variabile` | sì | `temperatura`, `precipitazioni` oppure `vento` |
| `inizio`, `fine` | sì | ISO 8601 con fuso orario. In UTC devono essere ore intere, dall'ora corrente a 72 ore dopo. `fine` è esclusa |
| `limite` | no | Numero massimo di località cercate per `nome`, da 1 a 5 (default 5). Con `lat` e `lon` il risultato è sempre uno |

Nelle URL il carattere `+` del fuso orario va codificato come `%2B`.

Esempio (date da adattare al momento della richiesta):

```text
GET /api/v1/forecast/?nome=Bergamo&variabile=temperatura&inizio=2026-12-28T06:00:00Z&fine=2026-12-28T12:00:00Z&limite=1
```

## Risposta 200

`risultati` è sempre un array, nell'ordine del servizio di geocoding. Ogni elemento contiene `localita` e, in alternativa, `previsione` oppure `errore`.

```json
{
  "versione": "1",
  "variabile": "temperatura",
  "unita": "°C",
  "intervallo": {"inizio": "2026-12-28T06:00:00Z", "fine": "2026-12-28T07:00:00Z"},
  "risultati": [
    {
      "localita": {"nome": "Bergamo", "regione": "Lombardia", "paese": "Italia",
        "latitudine": 45.696, "longitudine": 9.6672},
      "previsione": {
        "passo_ore": 1,
        "metodo_aggregazione": "media",
        "istanti": [
          {
            "istante": "2026-12-28T06:00:00Z",
            "fonti": ["met_norway", "open_meteo"],
            "valore": 7.0,
            "statistiche": {"media": 7.0, "mediana": 7.0, "minimo": 4.0, "massimo": 10.0,
              "deviazione_standard": 3.0, "media_pesata": 7.0},
            "concordanza": 0.4,
            "anomalie": [
              {"fonte": "met_norway", "valore": 10.0, "punteggio": 3.0},
              {"fonte": "open_meteo", "valore": 4.0, "punteggio": 3.0}
            ]
          }
        ],
        "fonti_non_disponibili": [],
        "attribuzioni": ["Weather data by Open-Meteo.com", "Data from MET Norway"]
      }
    }
  ]
}
```

- `statistiche`, `valore` e `concordanza` sono `null` negli istanti con meno di due fonti.
- `concordanza` è compresa tra 0 e 1.
- `passo_ore` e `metodo_aggregazione` sono configurati da Django Admin (R-07): gli istanti sono distanziati di `passo_ore` ore e `valore` è la statistica indicata da `metodo_aggregazione` (`media`, `mediana` o `media_pesata`).
- Per le precipitazioni il valore all'istante *t* si riferisce a [t − `passo_ore`, t): con passo di un'ora è la quantità dell'ora precedente (ADR-004), con passo maggiore la somma delle ore del passo.
- Con `lat` e `lon`, `regione` e `paese` sono stringhe vuote e `nome` riporta le coordinate.

Se una località non ha almeno due fonti e altre sì, il suo elemento contiene:

```json
{"localita": {}, "errore": {"codice": "fonti_insufficienti", "messaggio": "…", "fonti_non_disponibili": ["met_norway"]}}
```

## Errori

```json
{"versione": "1", "errore": {"codice": "parametri_non_validi", "messaggio": "…",
  "dettagli": [{"parametro": "variabile", "messaggio": "…"}]}}
```

| Status | `codice` | Caso |
|---|---|---|
| 401 | `api_key_mancante` | Header `X-API-Key` assente o vuoto |
| 401 | `api_key_non_valida` | Chiave non registrata |
| 403 | `api_key_revocata` | Chiave revocata dall'amministratore |
| 403 | `api_key_scaduta` | Chiave oltre la data di scadenza |
| 400 | `parametri_non_validi` | Parametri mancanti o non validi (tutti elencati in `dettagli`) |
| 404 | `localita_non_trovata` | Nessuna località corrisponde al nome |
| 405 | `metodo_non_consentito` | Metodo diverso da `GET` (verificato prima dell'API key) |
| 503 | `geocoding_non_disponibile` | Servizio di geocoding in errore |
| 503 | `fonti_insufficienti` | Nessuna località ha almeno due fonti. `dettagli` riporta `localita` e `fonti_non_disponibili` |

## Sequenza S-03

![Diagramma di sequenza S-03](architecture/sequence_diagram_03.png)
