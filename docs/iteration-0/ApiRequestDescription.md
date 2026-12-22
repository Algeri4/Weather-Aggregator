# Specifiche delle API Esterne (`ApiRequestDescription.md`)

**Progetto:** *Weather Aggregator* — Progettazione, Algoritmi e Computabilità (a.a. 2026/27)  
**Artefatto collegato:** Vincolo `V-02` (*Iterazione 0 — Envisioning*), componente `Acquisizione` (`Adattatore fonte 1..n`) e `Localizzazione`; contratto tra adattatori e `Normalizzazione` definito in [ADR-004](../iteration-1/adr/ADR-004-contratto-comune-adattatori.md)

Questo documento descrive nel dettaglio tutte le API REST esterne integrate nel sistema per la conversione delle località in coordinate geografiche (*geocoding*) e per l'acquisizione delle previsioni meteorologiche multi-fonte. Ogni specifica è stata verificata sia sulle documentazioni ufficiali dei rispettivi provider sia tramite chiamate reali eseguite su Postman (coordinate di riferimento: **Bergamo**, `lat = 45.6960`, `lon = 9.6672`).

> **Data di verifica:** [gg/mm/aaaa]. Limiti, piani gratuiti e termini d'uso dei provider possono cambiare: le informazioni vanno ricontrollate prima della consegna.

---

## 1. Riepilogo comparativo delle fonti integrate

| Categoria | Provider | Piano / Costo | Autenticazione | Limiti piano gratuito (*Rate-limit*) | Passo temporale | Attribuzione obbligatoria (`V-02`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Geocoding** | **Open-Meteo Geocoding** | Gratuito (non commerciale) | Nessuna | `600 req/min`, `5.000 req/ora`, `10.000 req/giorno`, `300.000 req/mese` | — (puntuale) | *"Weather data by Open-Meteo.com"* (CC BY 4.0) |
| **Meteo 1** | **Open-Meteo Forecast** | Gratuito (non commerciale) | Nessuna | `600 req/min`, `5.000 req/ora`, `10.000 req/giorno`, `300.000 req/mese` (condiviso) | Orario (`1h`, fino a 16 giorni) | *"Weather data by Open-Meteo.com"* (CC BY 4.0) |
| **Meteo 2** | **MET Norway (Locationforecast 2.0)** | Gratuito (open data) | Nessuna (obbligatorio header `User-Agent` identificativo) | Max `20 req/sec` globali; obbligo di rispettare header `Expires` / `If-Modified-Since` | Orario (`1h` fino a ~60h, poi `6h`) | *"Data from MET Norway"* (CC BY 4.0 / NLOD 2.0) |
| **Meteo 3** | **Visual Crossing (Timeline API)** | Gratuito (*Free Plan*) | API Key (`key=...`) | `1.000 record/giorno` (ogni ora/giorno restituito conta come 1 record) | Orario (`1h`) + dati osservati (`obs`) | *"Powered by Visual Crossing Weather"* |
| **Meteo 4** | **WeatherAPI.com (Forecast API)** | Gratuito (*Free Plan*) | API Key (`key=...`) | `100.000 req/mese`, max `10 req/sec` | Orario (`1h`, fino a 3 giorni) | *"Powered by WeatherAPI.com"* |
| **Meteo 5** | **OpenWeatherMap (5 Day / 3 Hour Forecast)** | Gratuito (*Free Access*) | API Key (`appid=...`) | `60 req/min`, `1.000.000 req/mese` | Tri-orario (`3h`, 40 slot = 5 giorni) | *"Weather data provided by OpenWeather"* (ODbL) |

> **Nota sulla sicurezza (`NF-02`):** Tutte le API key devono essere salvate esclusivamente nel file locale `.env` (escluso dal tracciamento Git) e mai inserite in chiaro nel codice sorgente o nei file di test/fixture.

---

## 2. Servizio di Geocoding (da testo località a coordinate)

### 2.1 Open-Meteo Geocoding API
* **Introduzione e piano:** Servizio gratuito per uso non commerciale (licenza **CC BY 4.0**), basato su database geografici aperti (GeoNames). Non richiede registrazione né API key.
* **Limiti di utilizzo:** Condivide le quote del piano *Free / Open-Access* di Open-Meteo: fino a **600 richieste/minuto**, **5.000 richieste/ora**, **10.000 richieste/giorno** e **300.000 richieste/mese** per indirizzo IP.

#### Costruzione della richiesta HTTP (`GET`)
* **Endpoint base:** `https://geocoding-api.open-meteo.com/v1/search`
* **Parametri query string:**
  * `name` *(obbligatorio)*: stringa di ricerca (nome della città o CAP, es. `Bergamo`). Se lungo almeno 3 caratteri effettua ricerca per prefisso *case-insensitive*.
  * `count` *(opzionale, default `10`)*: numero massimo di risultati da restituire (da `1` a `100`).
  * `language` *(opzionale, default `en`)*: codice lingua ISO-639-1 per localizzare i nomi amministrativi (es. `it`).
  * `countryCode` *(opzionale)*: codice paese ISO-3166-1 alpha-2 per filtrare eventuali omonimie (es. `IT`).
  * `format` *(opzionale, default `json`)*: formato di output (`json` oppure `protobuf`).
* **Esempio di richiesta completa:**
  ```http
  GET https://geocoding-api.open-meteo.com/v1/search?name=Bergamo&count=5&language=it&format=json
  ```

#### Formato della risposta e mappatura campi (`Localizzazione`)
La risposta è un oggetto JSON contenente l'array `results` (assente se la query non produce corrispondenze). Ogni elemento rappresenta una località candidata:

| Campo JSON | Tipo | Unità / Formato | Utilizzo in `Localizzazione` |
| :--- | :--- | :--- | :--- |
| `results[].id` | `int` | Identificativo GeoNames | Identificativo univoco della località |
| `results[].name` | `string` | Testo localizzato (`language`) | Nome principale della località (es. `"Bergamo"`) |
| `results[].latitude` | `float` | Gradi decimali WGS84 (`[-90, 90]`) | Latitudine da passare agli adattatori meteo (es. `45.69601`) |
| `results[].longitude` | `float` | Gradi decimali WGS84 (`[-180, 180]`) | Longitudine da passare agli adattatori meteo (es. `9.66721`) |
| `results[].elevation` | `float` | Metri s.l.m. (`m`) | Altitudine della località (es. `249.0`) |
| `results[].timezone` | `string` | Identificativo IANA | Fuso orario locale (es. `"Europe/Rome"`) |
| `results[].country` / `country_code` | `string` | Nome paese / ISO alpha-2 | Disambiguazione geografica (es. `"Italia"`, `"IT"`) |
| `results[].admin1` / `admin2` | `string` | Regione / Provincia | Disambiguazione amministrativa (es. `"Lombardia"`, `"Bergamo"`) |

> **Vincolo operativo per gli adattatori successivi:** Prima di passare `latitude` e `longitude` agli adattatori meteorologici, le coordinate vanno arrotondate/troncate a **4 cifre decimali** (es. `45.6960`, `9.6672`, precisione ~11 metri) per rispettare i termini d'uso di MET Norway ed evitare miss inutili in cache.

* **Documentazione ufficiale:** [Open-Meteo Geocoding API Docs](https://open-meteo.com/en/docs/geocoding-api)

---

## 3. Servizi Meteorologici (`Acquisizione` e `Normalizzazione`)

Secondo l'ADR-004, ogni adattatore (`AdattatoreMeteo`) legge il formato della propria fonte e restituisce una `SerieGrezza` per variabile, con timestamp già in UTC, valori mancanti come `None` e precipitazioni riferite all'ora precedente. Il modulo `Normalizzazione` converte poi le serie nello standard interno comune:
* **Temperatura:** gradi Celsius (`°C`)
* **Precipitazioni:** millimetri (`mm`) su passo orario (`1h`)
* **Velocità del vento:** chilometri orari (`km/h`)
* **Riferimento temporale:** internamente tutti i timestamp sono convertiti in **UTC** e allineati sulla griglia oraria comune; la conversione nel fuso orario della località avviene solo in fase di visualizzazione. Lavorare in UTC evita ambiguità nei cambi di ora legale/solare e rende confrontabili fonti che restituiscono orari locali e orari UTC.

---

### 3.1 Open-Meteo Weather Forecast API
* **Introduzione e piano:** API open-source gratuita per scopi non commerciali (licenza **CC BY 4.0**), che aggrega modelli meteorologici nazionali (ECMWF, DWD ICON, NOAA GFS, Météo-France, ecc.). Non richiede API key.
* **Limiti di utilizzo:** Fino a **600 req/min**, **5.000 req/ora**, **10.000 req/giorno** e **300.000 req/mese**.

#### Costruzione della richiesta HTTP (`GET`)
* **Endpoint base:** `https://api.open-meteo.com/v1/forecast`
* **Parametri query string:**
  * `latitude`, `longitude` *(obbligatori)*: coordinate WGS84 in gradi decimali.
  * `hourly` *(obbligatorio)*: lista separata da virgola delle variabili richieste: `temperature_2m,precipitation,wind_speed_10m` (eventualmente `relative_humidity_2m,pressure_msl,cloud_cover`).
  * `timezone` *(consigliato)*: `auto` (risolve automaticamente il fuso orario locale della coordinata, es. `Europe/Rome`) oppure identificativo IANA.
  * `forecast_days` *(opzionale, default `7`, max `16`)*: numero di giorni di previsione (es. `3` o `4` per coprire pienamente l'orizzonte massimo di 72h).
  * `temperature_unit` *(default `celsius`)*, `wind_speed_unit` *(default `kmh`)*, `precipitation_unit` *(default `mm`)*.
  * `models` *(opzionale)*: elenco separato da virgola dei modelli numerici da interrogare singolarmente (es. `ecmwf_ifs025,gfs_seamless,icon_seamless`). Senza questo parametro Open-Meteo restituisce un'unica previsione combinata (*best match*). Richiedendo più modelli, ogni variabile nella risposta riporta il nome del modello come suffisso (es. `temperature_2m_ecmwf_ifs025`); trattare ogni modello come fonte distinta è una possibile estensione, **non adottata nell'iterazione 1** (l'adattatore usa la previsione combinata). *[Nomi dei modelli e formato dei suffissi da verificare con Postman.]*
* **Esempio di richiesta completa:**
  ```http
  GET https://api.open-meteo.com/v1/forecast?latitude=45.6960&longitude=9.6672&hourly=temperature_2m,precipitation,wind_speed_10m&timezone=auto&forecast_days=4
  ```

#### Formato della risposta e mappatura campi
La risposta JSON contiene i metadati della cella (`latitude`, `longitude`, `timezone`, `utc_offset_seconds`), l'oggetto `hourly_units` e l'oggetto `hourly` composto da array paralleli indicizzati per ora (`00:00` del giorno corrente fino a `23:00` dell'ultimo giorno richiesto):

| Campo JSON | Unità restituita | Conversione (adattatore → `Normalizzazione`) | Note |
| :--- | :--- | :--- | :--- |
| `hourly.time[i]` | ISO-8601 locale senza offset (`"YYYY-MM-DDTHH:MM"`) | Associare il fuso indicato in `timezone` (`"Europe/Rome"`) | Passo fisso di `1 ora` |
| `hourly.temperature_2m[i]` | `°C` (`celsius`) | Nessuna conversione (`1:1`) | Temperatura dell'aria a 2 m dal suolo |
| `hourly.precipitation[i]` | `mm` | Nessuna conversione (`1:1`) | Precipitazione totale nell'**ora precedente** l'istante indicato, cioè nell'intervallo `[t-1h, t)` (`rain + showers + snowfall`) |
| `hourly.wind_speed_10m[i]` | `km/h` (`kmh`) | Nessuna conversione (`1:1`) | Velocità del vento a 10 m dal suolo |

* **Documentazione ufficiale:** [Open-Meteo Weather Forecast API Docs](https://open-meteo.com/en/docs)

---

### 3.2 MET Norway — Locationforecast 2.0 API
* **Introduzione e piano:** Servizio meteorologico ufficiale del *Norwegian Meteorological Institute* (MET Norway), gratuito e open-data con copertura globale ad alta risoluzione (licenza **CC BY 4.0** / **NLOD 2.0**). Non richiede API key.
* **Limiti e condizioni obbligatorie (Terms of Service):**
  1. **Header `User-Agent` obbligatorio:** Ogni richiesta deve includere un header `User-Agent` univoco con nome applicazione e contatto (es. `User-Agent: WeatherAggregator/1.0 (https://github.com/Algeri4/Weather-Aggregator)`). Richieste prive di `User-Agent` o con stringhe generiche ricevono `403 Forbidden`.
  2. **Massimo 4 decimali nelle coordinate:** Coordinate con 5 o più cifre decimali vengono bloccate con `403 Forbidden`.
  3. **Traffico e caching:** Limite massimo di **20 richieste/secondo** globali per applicazione; obbligo di non ripetere richieste identiche prima della scadenza indicata nell'header HTTP `Expires` (supporta anche `If-Modified-Since` → `304 Not Modified`).

#### Costruzione della richiesta HTTP (`GET`)
* **Endpoint base:** `https://api.met.no/weatherapi/locationforecast/2.0/compact`
* **Header HTTP obbligatorio:**
  ```http
  User-Agent: WeatherAggregator/1.0 (https://github.com/Algeri4/Weather-Aggregator)
  ```
* **Parametri query string:**
  * `lat` *(obbligatorio)*: latitudine con al massimo 4 decimali (es. `45.6960`).
  * `lon` *(obbligatorio)*: longitudine con al massimo 4 decimali (es. `9.6672`).
  * `altitude` *(opzionale)*: altitudine intera in metri s.l.m. per correzione barometrica/termica.
* **Esempio di richiesta completa:**
  ```http
  GET https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=45.6960&lon=9.6672
  ```

#### Formato della risposta e mappatura campi
La risposta è un oggetto GeoJSON (`type: "Feature"`) in cui `properties.timeseries` contiene una lista cronologica di istanti previsionali (circa 80–90 slot su 9–10 giorni: passo **orario `1h`** per le prime ~60 ore, poi passo **6-orario `6h`**). Poiché l'orizzonte del sistema è di 72 ore, le ultime ~12 ore dell'orizzonte vanno ricampionate sulla griglia oraria anche per temperatura e vento (vedi sezione 5):

| Campo JSON | Unità restituita | Conversione (adattatore → `Normalizzazione`) | Note |
| :--- | :--- | :--- | :--- |
| `properties.timeseries[i].time` | ISO-8601 UTC (`"YYYY-MM-DDTHH:MM:SSZ"`) | Già in UTC: conversione in `datetime` *aware* (adattatore) | Dopo ~60h il passo passa da `1h` a `6h` |
| `data.instant.details.air_temperature` | `°C` (`celsius`) | Nessuna conversione (`1:1`) | Temperatura istantanea all'ora indicata |
| `data.next_1_hours.details.precipitation_amount` | `mm` | Nessuna conversione (`1:1`); **associare all'istante `t+1h`** per uniformarsi alla convenzione di Open-Meteo | Riferita all'**ora successiva** `[t, t+1h)`. Presente negli slot orari (`1h`). Oltre ~60h è disponibile solo `next_6_hours.details.precipitation_amount`, ripartito uniformemente (`/ 6`) |
| `data.instant.details.wind_speed` | `m/s` | **Moltiplicare per `3.6`** (`m/s × 3.6 → km/h`) | Velocità istantanea del vento a 10 m |

* **Documentazione ufficiale:** [MET Norway Locationforecast 2.0 Docs](https://api.met.no/weatherapi/locationforecast/2.0/documentation) · [MET API Terms of Service](https://api.met.no/doc/TermsOfService)

---

### 3.3 Visual Crossing — Timeline Weather API
* **Introduzione e piano:** Servizio commerciale che offre un **Free Plan** permanente gratuito previo ottenimento di una API key (1.000 record/giorno inclusi), adatto a progetti accademici e prototipi. Fornisce nella stessa risposta sia i dati orari già osservati della giornata (`source: "obs"`) sia le previsioni orarie (`source: "fcst"`).
* **Limiti di utilizzo:** Fino a **1.000 record al giorno** sul piano gratuito (ogni slot orario o giornaliero restituito consuma 1 record; limitando `include=hours` e richiedendo solo 4 giorni `today/next3days` si consumano **96 record per chiamata**, consentendo circa 10 chiamate *cache-miss* al giorno).

#### Costruzione della richiesta HTTP (`GET`)
* **Endpoint base:** `https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{location}/{date1}/{date2}`
* **Parametri di percorso (*path parameters*):**
  * `{location}` *(obbligatorio)*: coordinate `lat,lon` (es. `45.6960,9.6672`) oppure nome località URL-encoded.
  * `{date1}` e `{date2}` *(opzionali)*: intervallo temporale (es. `today/next3days` per ottenere esattamente i 4 giorni necessari all'orizzonte di 72h ed evitare di consumare record per tutti i 15 giorni di default).
* **Parametri query string:**
  * `unitGroup` *(obbligatorio per unità metriche)*: `metric` (restituisce `°C`, `mm`, `km/h`; il default americano è `us`).
  * `include` *(consigliato)*: `hours` (limita il payload ai soli dati orari, riducendo banda e consumo quota).
  * `elements` *(opzionale)*: filtro campi per ottimizzare la risposta, es. `datetime,datetimeEpoch,temp,precip,windspeed,source`.
  * `key` *(obbligatorio)*: API key dell'account (`VISUAL_CROSSING_API_KEY`).
  * `contentType` *(default `json`)*: `json`.
* **Esempio di richiesta completa:**
  ```http
  GET https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/45.6960,9.6672/today/next3days?unitGroup=metric&include=hours&elements=datetime,datetimeEpoch,temp,precip,windspeed,source&key={VISUAL_CROSSING_API_KEY}&contentType=json
  ```

#### Formato della risposta e mappatura campi
La risposta JSON espone `timezone` (es. `"Europe/Rome"`), `tzoffset` e l'array `days[]`, ciascuno contenente l'array `hours[]` con i 24 slot giornalieri:

| Campo JSON | Unità restituita (`unitGroup=metric`) | Conversione (adattatore → `Normalizzazione`) | Note |
| :--- | :--- | :--- | :--- |
| `days[d].datetime` + `hours[h].datetime` | Data `"YYYY-MM-DD"` + ora `"HH:MM:SS"` (locale) | Concatenare in `"YYYY-MM-DDTHH:MM"` nel fuso `timezone` | Disponibile anche `hours[h].datetimeEpoch` (Unix UTC) |
| `days[d].hours[h].temp` | `°C` | Nessuna conversione (`1:1`) | Temperatura oraria |
| `days[d].hours[h].precip` | `mm` | Se `null`, trattare come **dato mancante** (`None`), non come `0.0` | Precipitazione oraria in mm. Un valore `null` indica l'assenza del dato e non l'assenza di pioggia: sostituirlo con `0.0` altererebbe le statistiche aggregate *[semantica di `null` da confermare sulla documentazione]* |
| `days[d].hours[h].windspeed` | `km/h` | Nessuna conversione (`1:1`) | Velocità media del vento in km/h |

* **Documentazione ufficiale:** [Visual Crossing Timeline Weather API Docs](https://www.visualcrossing.com/resources/documentation/weather-api/timeline-weather-api/) · [Visual Crossing Free Plan Limits](https://www.visualcrossing.com/resources/documentation/visual-crossing-weather-free-plan-free-weather-data-for-analysts-and-api-developers/)

---

### 3.4 WeatherAPI.com — Forecast API
* **Introduzione e piano:** Servizio meteorologico REST con piano **Free** ($0/mese permanente, senza carta di credito) che offre previsioni orarie fino a **3 giorni** (72 ore civili: oggi, domani e dopodomani).
* **Limiti di utilizzo:** Fino a **100.000 chiamate/mese** e massimo **10 richieste/secondo** sul piano *Free*.

#### Costruzione della richiesta HTTP (`GET`)
* **Endpoint base:** `https://api.weatherapi.com/v1/forecast.json`
* **Parametri query string:**
  * `key` *(obbligatorio)*: API key dell'account (`WEATHERAPI_KEY`).
  * `q` *(obbligatorio)*: coordinate `lat,lon` (es. `45.6960,9.6672`) oppure nome città.
  * `days` *(obbligatorio per il forecast)*: intero da `1` a `3` sul piano Free (impostare `days=3`).
  * `aqi` *(opzionale, default `no`)*: `no` (disabilita dati qualità dell'aria non necessari).
  * `alerts` *(opzionale, default `no`)*: `no` (disabilita allerte testuali non necessarie).
* **Esempio di richiesta completa:**
  ```http
  GET https://api.weatherapi.com/v1/forecast.json?key={WEATHERAPI_KEY}&q=45.6960,9.6672&days=3&aqi=no&alerts=no
  ```

#### Formato della risposta e mappatura campi
La risposta JSON contiene `location` (con `tz_id: "Europe/Rome"` e `localtime`), `current` e `forecast.forecastday[]` (3 oggetti giornalieri, ciascuno con `hour[]` da `00:00` a `23:00`):

| Campo JSON | Unità restituita | Conversione (adattatore → `Normalizzazione`) | Note |
| :--- | :--- | :--- | :--- |
| `forecast.forecastday[d].hour[h].time` | Stringa locale `"YYYY-MM-DD HH:MM"` | Sostituire lo spazio con `"T"` e associare `location.tz_id` | Gli ultimi ~10 slot dell'orizzonte 72h possono mancare perché `days=3` parte dalle `00:00` odierne |
| `forecast.forecastday[d].hour[h].temp_c` | `°C` | Nessuna conversione (`1:1`) | Esiste anche `temp_f` (°F), da ignorare |
| `forecast.forecastday[d].hour[h].precip_mm` | `mm` | Nessuna conversione (`1:1`) | Sempre valorizzato (es. `0.0`) |
| `forecast.forecastday[d].hour[h].wind_kph` | `km/h` | Nessuna conversione (`1:1`) | Esiste anche `wind_mph`, da ignorare |

* **Documentazione ufficiale:** [WeatherAPI.com Documentation](https://www.weatherapi.com/docs/) · [WeatherAPI Pricing & Free Plan](https://www.weatherapi.com/pricing)

---

### 3.5 OpenWeatherMap — 5 Day / 3 Hour Forecast API
* **Introduzione e piano:** Uno dei provider meteorologici più diffusi; il piano gratuito **Free Access** (attivato tramite API key gratuita) include l'endpoint `/data/2.5/forecast` che fornisce previsioni per **5 giorni** con risoluzione temporale di **3 ore** (40 intervalli). *(Nota: l'endpoint `/data/2.5/weather` restituisce solo il meteo istantaneo attuale e non è sufficiente per gli orizzonti 24h/48h/72h).*
* **Limiti di utilizzo:** Fino a **60 richieste/minuto** e **1.000.000 richieste/mese** sul piano *Free Access*.

#### Costruzione della richiesta HTTP (`GET`)
* **Endpoint base:** `https://api.openweathermap.org/data/2.5/forecast`
* **Parametri query string:**
  * `lat`, `lon` *(obbligatori)*: coordinate geografiche in gradi decimali (es. `lat=45.6960&lon=9.6672`).
  * `appid` *(obbligatorio)*: API key dell'account (`OPENWEATHER_API_KEY`).
  * `units` *(consigliato, default `standard` = Kelvin)*: `metric` (restituisce temperature in `°C` e vento in `m/s`).
  * `cnt` *(opzionale, default `40`)*: numero di slot tri-orari da restituire (es. `cnt=26` copre $26 \times 3 = 78\text{ ore}$, sufficienti per l'orizzonte massimo di 72h).
  * `lang` *(opzionale)*: codice lingua per le descrizioni testuali (es. `it`).
* **Esempio di richiesta completa:**
  ```http
  GET https://api.openweathermap.org/data/2.5/forecast?lat=45.6960&lon=9.6672&units=metric&cnt=26&appid={OPENWEATHER_API_KEY}
  ```

#### Formato della risposta e mappatura campi
La risposta JSON espone `cod` (`"200"`), `cnt` (`40`), `city` (con `name`, `coord`, `timezone` in secondi da UTC, es. `3600`) e l'array `list[]` di 40 slot con passo **3 ore**:

| Campo JSON | Unità restituita (`units=metric`) | Conversione (adattatore → `Normalizzazione`) | Note |
| :--- | :--- | :--- | :--- |
| `list[i].dt` / `list[i].dt_txt` | Unix UTC (`int`) / `"YYYY-MM-DD HH:MM:SS"` UTC | Già in UTC: conversione in `datetime` *aware* (adattatore) | Passo nativo di `3 ore`; `dt` è l'istante a cui si riferisce la previsione |
| `list[i].main.temp` | `°C` | Nessuna conversione (`1:1`); **interpolazione lineare** sulle ore intermedie (`Normalizzazione`) | Senza `units=metric` sarebbe in Kelvin |
| `list[i].rain["3h"]` *(opzionale)* | `mm` (accumulati nelle 3 ore) | **Campo opzionale:** se assente vale `0.0` ("nessuna pioggia prevista"), non dato mancante. La quantità *P* = `rain["3h"]` + `snow["3h"]` è ripartita dall'adattatore come *P*/3 sugli istanti `dt−2h`, `dt−1h` e `dt` (valori marcati come stimati) | Secondo la documentazione ufficiale `rain.3h` è il volume delle **ultime 3 ore**: la finestra è quindi `(dt−3h, dt]`. L'oggetto `"rain"` è presente **solo** quando è prevista pioggia (es. `"rain": {"3h": 0.14}`); analogamente `snow["3h"]` |
| `list[i].wind.speed` | `m/s` | **Moltiplicare per `3.6`** (`m/s × 3.6 → km/h`) | Anche con `units=metric` il vento resta in `m/s` |

* **Documentazione ufficiale:** [OpenWeatherMap 5 Day / 3 Hour Forecast Docs](https://openweathermap.org/forecast5) · [OpenWeatherMap API Overview & Pricing](https://openweathermap.org/api)

---

## 4. Tabella riassuntiva delle regole per `Normalizzazione` (`R-02`)

| Provider | Timestamp sorgente | Fuso orario sorgente | Temperatura (`→ °C`) | Precipitazioni (`→ mm` nell'ora) | Vento (`→ km/h`) | Passo nativo → Griglia `1h` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo** | `hourly.time[i]` | Locale (`timezone`) | `temperature_2m` (`× 1`) | `precipitation` (`× 1`) | `wind_speed_10m` (`× 1`) | `1h` → Diretto |
| **MET Norway** | `timeseries[i].time` | UTC (`Z`) | `air_temperature` (`× 1`) | `next_1_hours...precipitation_amount` (`× 1`, istante `t+1h`) | `wind_speed × 3.6` | `1h` (fino a ~60h), poi `6h` → interpolazione lineare (temperatura, vento) |
| **Visual Crossing** | `day.datetime` + `hour.datetime` | Locale (`timezone`) | `temp` (`× 1`) | `precip` (`null` → dato mancante) | `windspeed` (`× 1`) | `1h` → Diretto |
| **WeatherAPI.com** | `hour.time` (`" "` → `"T"`) | Locale (`location.tz_id`) | `temp_c` (`× 1`) | `precip_mm` (`× 1`) | `wind_kph` (`× 1`) | `1h` → Diretto (max ~62h future) |
| **OpenWeatherMap** | `dt` (Unix) / `dt_txt` | UTC | `main.temp` (`× 1`) | `(rain.3h + snow.3h) / 3` su `dt−2h … dt` (assente → `0.0`) | `wind.speed × 3.6` | `3h` → interpolazione lineare (temperatura, vento) |

---

## 5. Regole di allineamento sulla griglia oraria comune

Le fonti differiscono per passo temporale e per convenzione di riferimento delle precipitazioni. Le regole seguenti sono quelle decise nell'ADR-004 (§6); la colonna *Responsabile* indica il componente che le applica:

| Situazione | Variabili | Regola | Responsabile |
| :--- | :--- | :--- | :--- |
| Passo orario nativo | tutte | Nessun ricampionamento | — |
| Passo di 3 h (OpenWeatherMap) o 6 h (MET Norway oltre ~60h) | temperatura, vento | **Interpolazione lineare** tra i due istanti noti più vicini: v(t) = v(t₀) + (v(t₁) − v(t₀)) · (t − t₀) / (t₁ − t₀). Esempio: 4 °C alle 00 e 7 °C alle 03 → 5 °C alle 01 e 6 °C alle 02 | `Normalizzazione` |
| Passo di 3 h o 6 h | precipitazioni | **Ripartizione uniforme** dell'accumulo sulle ore della finestra (`/ 3` o `/ 6`) | Adattatore |
| Precipitazione riferita all'ora successiva (MET Norway) | precipitazioni | Traslazione all'istante `t+1h`, per uniformarsi alla convenzione "ora precedente" di Open-Meteo | Adattatore |
| Istante non coperto dalla fonte (es. WeatherAPI oltre ~62h) | tutte | Valore **mancante** (`None`): la fonte è esclusa dalle statistiche di quell'istante, senza estrapolazione | `Normalizzazione` |

L'interpolazione lineare e la ripartizione uniforme sono approssimazioni: introducono un errore che va considerato nel confronto tra fonti con passo nativo orario e fonti con passo più ampio. Per questo i valori così ottenuti sono marcati come **stimati** (`SerieGrezza.stimati`, `SerieTemporale.stimati`) e il confronto tra fonti (R-03) li distingue da quelli forniti direttamente.

---

## 6. Configurazione delle credenziali (`.env`)

Le API key e gli identificativi richiesti dai provider sono letti dalle variabili d'ambiente definite nel file `.env` (escluso da Git). Il file `.env.example` versionato deve elencarle senza valori:

```dotenv
# Credenziali delle API meteorologiche (NF-02: mai versionare i valori reali)
VISUAL_CROSSING_API_KEY=
WEATHERAPI_KEY=
OPENWEATHER_API_KEY=

# Identificativo obbligatorio per MET Norway (Terms of Service)
MET_NORWAY_USER_AGENT=WeatherAggregator/1.0 (https://github.com/Algeri4/Weather-Aggregator)
```

---

## 7. Attribuzioni da riportare nell'interfaccia (`V-02`)

Le attribuzioni richieste dalle licenze devono comparire nella pagina dei risultati per ciascuna fonte utilizzata:

- *Weather data by Open-Meteo.com* (CC BY 4.0) — anche per il servizio di geocoding
- *Data from MET Norway* (CC BY 4.0 / NLOD 2.0)
- *Powered by Visual Crossing Weather*
- *Powered by WeatherAPI.com*
- *Weather data provided by OpenWeather* (ODbL)