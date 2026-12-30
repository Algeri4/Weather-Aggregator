@echo off
rem Avvio di Weather Aggregator su Windows: doppio clic su questo file.
rem Al primo avvio crea l'ambiente virtuale .venv e installa le dipendenze (sezione 11.1 del README).

setlocal
cd /d "%~dp0"

rem --- Python 3.12 o successivo ------------------------------------------------------------
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY goto python_mancante
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if errorlevel 1 goto python_mancante

rem --- Ambiente virtuale ---------------------------------------------------------------------
if not exist ".venv\Scripts\activate.bat" (
    echo Creazione dell'ambiente virtuale .venv...
    %PY% -m venv .venv
    if errorlevel 1 goto errore
)
call .venv\Scripts\activate.bat

rem --- Dipendenze: installate al primo avvio e quando requirements.txt cambia --------------
fc /b requirements.txt .venv\requisiti_installati.txt >nul 2>&1
if errorlevel 1 (
    echo Installazione delle dipendenze, attendere...
    python -m pip install --upgrade pip >nul
    python -m pip install -r requirements.txt
    if errorlevel 1 goto errore
    copy /y requirements.txt .venv\requisiti_installati.txt >nul
)

rem --- File .env con le API key delle fonti -------------------------------------------------
if not exist ".env" (
    echo.
    echo ATTENZIONE: file .env non trovato.
    echo Il sito funziona solo con le fonti senza API key: Open-Meteo e MET Norway.
    echo Per usare tutte le fonti copia .env.example in .env e inserisci le chiavi.
    echo.
)

rem --- Database e avvio del server ----------------------------------------------------------
cd src
python manage.py migrate --noinput
if errorlevel 1 goto errore

rem Apre il browser dopo qualche secondo, il tempo di avviare il server.
start "" cmd /c "timeout /t 3 >nul && start http://127.0.0.1:8000"
echo Server avviato su http://127.0.0.1:8000 - per fermarlo premi CTRL+C.
python manage.py runserver
goto fine

:python_mancante
echo Python 3.12 o successivo non trovato.
echo Installalo da https://www.python.org/downloads/ e riprova.
goto fine

:errore
echo.
echo Si e' verificato un errore: leggi i messaggi qui sopra.

:fine
pause
endlocal
