# ADR-004 — Pattern Adapter e contratto comune `SerieGrezza` per le fonti meteorologiche

| Campo | Valore |
|---|---|
| **Stato** | Accepted |
| **Data** | 2026-12-22 |
| **Autori** | M. Bertoli (proposta); approvato dal team (N. Algeri, Fiorentini, Magli) |
| **Requisiti correlati** | R-02, R-03, R-04, R-05, RNF-02, V-02 |
| **Componenti correlati** | `domain.acquisizione`, `domain.normalizzazione`, `domain.modello`, `domain.analisi` |

## 1. Contesto

Il sistema acquisisce previsioni da cinque fonti eterogenee (Open-Meteo, MET Norway, Visual Crossing, WeatherAPI.com, OpenWeatherMap). Allo stato attuale del repository (commit `66ec8aa`), ogni adattatore espone:

```python
def scarica_previsione(self, lat: float, lon: float) -> dict
```

e restituisce `{"fonte", "attribuzione", "dati"}`, dove `dati` è il JSON **originale** della fonte. Le fonti differiscono per:

| Aspetto | Open-Meteo | MET Norway | Visual Crossing | WeatherAPI.com | OpenWeatherMap |
|---|---|---|---|---|---|
| Struttura | `hourly.{time,…}` (array paralleli) | `properties.timeseries[]` | `days[].hours[]` | `forecast.forecastday[].hour[]` | `list[]` |
| Riferimento temporale | ora locale (`timezone=auto`) | UTC (`Z`) | ora locale + `datetimeEpoch` | ora locale + `time_epoch` | epoch `dt` (UTC) |
| Passo | 1 h | 1 h, poi 6 h | 1 h | 1 h | **3 h** |
| Vento | km/h | m/s | km/h | km/h (`wind_kph`) | m/s |
| Precipitazione | mm nell'ora precedente | mm nell'ora **successiva** (`next_1_hours`) | mm | mm (`precip_mm`) | mm in 3 h (`rain.3h`, se presente) |

Se la `Normalizzazione` ricevesse questi `dict`, dovrebbe conoscere il formato di ciascuna fonte: l'aggiunta di una nuova fonte richiederebbe di modificarla, in violazione di **RNF-02**. Inoltre R-02, R-03 e R-04 sono sviluppati da persone diverse in parallelo e hanno bisogno di un formato dati comune stabile.

## 2. Alternative considerate

1. **JSON grezzo fino alla Normalizzazione** (situazione attuale). Semplice per gli adattatori, ma concentra in `Normalizzazione` la conoscenza di tutti i formati; viola RNF-02.
2. **Adattatore che produce già dati normalizzati** (unità SI comuni, griglia allineata). Elimina la Normalizzazione come componente autonomo e duplica in ogni adattatore conversioni e allineamento.
3. **Adattatore che produce una `SerieGrezza` comune** per variabile, con unità e passo **dichiarati** ma non ancora convertiti; la `Normalizzazione` lavora solo su `SerieGrezza`.

## 3. Decisione (proposta)

Si adotta l'alternativa 3, applicando il pattern **Adapter** (target: `AdattatoreMeteo`, già presente nel codice).

### 3.1 Contratto

```python
# src/domain/modello/serie.py
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Variabile(Enum):
    TEMPERATURA = "temperatura"        # unità canonica: °C
    PRECIPITAZIONI = "precipitazioni"  # unità canonica: mm/h
    VENTO = "vento"                    # unità canonica: km/h


@dataclass(frozen=True)
class SerieGrezza:
    fonte: str
    variabile: Variabile
    unita: str                    # unità della fonte, es. "m/s", "km/h", "°C", "mm"
    valori: list[tuple[datetime, float | None]] = field(default_factory=list)
    stimati: frozenset[datetime] = frozenset()   # istanti con valore ricavato (§6), non fornito dalla fonte
```

Il passo temporale non è un campo: può variare all'interno della stessa serie (MET Norway) e si ricava dai timestamp. Gli istanti della griglia che la fonte non copre diventano `None`.

```python
# src/domain/acquisizione/base.py
class AdattatoreMeteo:
    nome_fonte = ""
    attribuzione = ""

    def scarica_previsione(self, lat: float, lon: float) -> list[SerieGrezza]:
        """Una SerieGrezza per ciascuna delle tre variabili."""
        dati = self._scarica_json(lat, lon)   # chiamata HTTP (codice attuale)
        return self._converti(dati)           # parsing specifico della fonte

    def _scarica_json(self, lat: float, lon: float) -> dict: ...
    def _converti(self, dati: dict) -> list[SerieGrezza]: ...
```

### 3.2 Ripartizione delle responsabilità

| Responsabilità | Adattatore (`acquisizione`) | `Normalizzazione` |
|---|---|---|
| Lettura della struttura JSON della fonte | ✔ | |
| Timestamp come `datetime` **aware in UTC** | ✔ | |
| Convenzione precipitazioni: il valore all'istante *t* è riferito a [t−1h, t) (spostamento di `next_1_hours` di MET Norway; ripartizione oraria delle quantità cumulate su 3 h o 6 h, §6) | ✔ | |
| Valore mancante o `null` → `None` | ✔ | |
| Conversione alle unità canoniche (m/s → km/h, …) | | ✔ |
| Allineamento sulla griglia oraria comune dell'`IntervalloTemporale` | | ✔ |
| Interpolazione lineare di temperatura e vento per i passi di 3 h e 6 h (§6) | | ✔ |

Una sola chiamata HTTP per fonte produce tutte e tre le serie, coerentemente con R-05 (caching) e con i limiti d'uso delle API (V-02).

## 4. Motivazione

- **RNF-02**: una nuova fonte richiede solo un nuovo adattatore che produca `SerieGrezza`; `Normalizzazione` e `Motore di analisi` restano invariati.
- **Lavoro in parallelo**: `SerieGrezza` (in ingresso alla Normalizzazione) e `SerieTemporale` (in uscita) sono il contratto tra R-01/R-02 e R-03/R-04.
- **Testabilità**: `_converti` si verifica con le fixture già presenti in `tests/fixtures/`, senza rete.
- Le conoscenze specifiche di una fonte (UTC, semantica delle precipitazioni) restano nell'adattatore di quella fonte.

## 5. Conseguenze

- Gli adattatori esistenti vanno modificati: l'HTTP attuale diventa `_scarica_json`; si aggiunge `_converti`. I test esistenti sugli errori HTTP restano validi; vanno aggiunti test su `_converti`.
- Open-Meteo: richiedere `timezone=GMT` invece di `auto` semplifica la conversione in UTC.
- Il diagramma delle classi dell'iterazione 1 va aggiornato: `IFonteMeteo.scarica(localita, variabile, intervallo)` diventa `AdattatoreMeteo.scarica_previsione(lat, lon): list[SerieGrezza]`; `SerieGrezza` perde `fuso_orario`, perché i timestamp sono già in UTC.
- `requisiti.md`, RNF-02: sostituire "conforme a `IAcquisizione`" con "conforme ad `AdattatoreMeteo`".

## 6. Trattamento delle fonti a passo maggiore di 1 h (deciso dal team)

Le fonti con passo maggiore di un'ora sono OpenWeatherMap (3 h) e MET Norway, che nella parte più lontana dell'orizzonte passa a 6 h. Il punto esatto di passaggio va verificato su una risposta reale. Il loro contributo viene portato sulla griglia oraria come segue.

1. **Temperatura e vento: interpolazione lineare**, a carico della `Normalizzazione` perché dipende solo dai buchi della serie e non dalla fonte. Si interpola tra i due istanti noti consecutivi *t₀* e *t₁*:

   v(t) = v(t₀) + (v(t₁) − v(t₀)) · (t − t₀) / (t₁ − t₀)

   Esempio: 4 °C alle 00:00 e 7 °C alle 03:00 danno 5 °C alle 01:00 e 6 °C alle 02:00. Non si estrapola: oltre l'ultimo istante noto il valore resta `None`.

2. **Precipitazioni: ripartizione uniforme** della quantità cumulata sulle ore della finestra, a carico dell'adattatore perché il significato della finestra è specifico di ciascuna fonte.
    - OpenWeatherMap: secondo la documentazione dell'endpoint *5 day / 3 hour forecast* (openweathermap.org/forecast5), `list.rain.3h` è il volume di pioggia delle ultime 3 ore e `list.dt` è espresso in UTC. La finestra è quindi (dt − 3 h, dt].
    - Con la convenzione del §3.2, in cui il valore all'istante *t* si riferisce a [t − 1 h, t), la quantità *P* viene assegnata come *P*/3 agli istanti dt − 2 h, dt − 1 h e dt.
    - Si somma `snow.3h` a `rain.3h` quando è presente. L'assenza del campo `rain` (o `snow`) indica 0 mm e non un dato mancante.
    - MET Norway: dove fornisce solo `next_6_hours`, la quantità viene ripartita in modo analogo come *P*/6 sulle sei ore.

3. **Tracciabilità dei valori stimati.** I valori interpolati o ripartiti non sono forniti direttamente dalla fonte. L'adattatore registra in `SerieGrezza.stimati` gli istanti ripartiti, la `Normalizzazione` vi aggiunge quelli interpolati e il campo passa in `SerieTemporale`. Così il confronto tra fonti (R-03) può distinguere i valori stimati da quelli originali.