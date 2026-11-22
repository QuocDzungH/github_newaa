@echo off
REM Mo man hinh xep lich tren may nay (Windows). Chi nghe o 127.0.0.1, nen trang, khong gui thong ke su dung.
cd /d "%~dp0.."
set PYTHONUTF8=1
if not exist ".venv\Scripts\streamlit.exe" (
  echo Chua cai dat. Chay app\setup.bat truoc.
  pause
  exit /b 1
)
if "%PORT%"=="" set PORT=8501
echo Mo trinh duyet tai http://127.0.0.1:%PORT%  (dong cua so nay de tat demo)
".venv\Scripts\streamlit.exe" run app\streamlit_app.py ^
  --server.address 127.0.0.1 ^
  --server.port %PORT% ^
  --server.maxUploadSize 5 ^
  --server.enableXsrfProtection true ^
  --browser.gatherUsageStats false ^
  --theme.base light %*
if errorlevel 1 pause
