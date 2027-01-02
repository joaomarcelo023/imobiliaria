@echo off
cd /d "%~dp0"
setlocal
set "PRODUCAO=0"
set "DEMO=1"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto ready
if exist "..\..\work\env\Scripts\python.exe" (
 set "PY=..\..\work\env\Scripts\python.exe"
 goto ready
)
py -3.12 -m venv .venv || goto error
"%PY%" -m pip install -r requirements.txt || goto error
:ready
"%PY%" manage.py migrate || goto error
"%PY%" manage.py seed_demo || goto error
"%PY%" manage.py dicionario || goto error
"%PY%" manage.py mapa_demo || goto error
echo Abra http://127.0.0.1:8000/
"%PY%" manage.py runserver 127.0.0.1:8000 --noreload
exit /b
:error
echo Confira o Python 3.12 e as dependencias no README.
pause
