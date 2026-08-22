@echo off
rem Edinaya tochka vhoda dlya Windows: dvoinoy schelchok zapuskaet konverter.
rem Pervyi zapusk sam sozdast okruzhenie i ustanovit zavisimosti.
rem VAZHNO: tolko ASCII v etom faile - cmd.exe lomaet kirillitsu v .bat.
cd /d "%~dp0"

set "PY=python"
where py >nul 2>nul && set "PY=py"
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo Python ne naiden. Ustanovite ego s https://www.python.org/downloads/
    echo Pri ustanovke otmette galochku "Add Python to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Pervyi zapusk: podgotovka okruzheniya, eto zaimet okolo minuty...
    %PY% -m venv .venv || (echo Ne udalos sozdat okruzhenie & pause & exit /b 1)
    ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt || (
        echo Ne udalos ustanovit zavisimosti & pause & exit /b 1
    )
)

echo Zapusk konvertera... Brauzer otkroetsya avtomaticheski.
echo Chtoby ostanovit programmu - zakroite eto okno.
".venv\Scripts\python.exe" converter.py --web
pause
