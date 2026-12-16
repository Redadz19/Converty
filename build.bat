@echo off
setlocal
cd /d "%~dp0"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
python scripts\create_icon.py
pyinstaller --noconfirm --clean --onefile --windowed --add-data "assets;assets" --icon "assets\waraqa.ico" --name EPS_to_PDF_PRO src\main.py
echo.
echo Build finished. Output: dist\EPS_to_PDF_PRO.exe
pause
