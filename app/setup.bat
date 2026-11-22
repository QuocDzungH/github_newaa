@echo off
REM Cai dat demo xep lich tren Windows 10/11 (lam 1 lan). Bam dup file nay, hoac chay: app\setup.bat
REM Viec lam: tim Python 3.11+, tao .venv, cai thu vien, sinh 3 file du lieu gia lap.
setlocal
cd /d "%~dp0.."
set PYTHONUTF8=1
set "VPY=.venv\Scripts\python.exe"

echo [1/4] Kiem tra thu muc: %CD%
echo %CD% | findstr /i "OneDrive" >nul
if not errorlevel 1 (
  echo   [CANH BAO] Thu muc nay nam trong OneDrive. OneDrive dong bo len cloud va de lam hong .venv.
  echo   Nen chuyen ca thu muc du an sang C:\SC04 roi chay lai file nay.
  echo.
)

echo [2/4] Tim Python 3.11 tro len...
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto have_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto have_python
echo   [LOI] Khong tim thay Python 3.11+.
echo   Cai Python tu https://www.python.org/downloads/windows/ va tich "Add python.exe to PATH".
echo   Neu go "python" ma Windows mo Microsoft Store: vao Settings ^> Apps ^> Advanced app settings
echo   ^> App execution aliases, tat 2 muc "python.exe" va "python3.exe", roi mo lai cua so lenh.
goto fail

:have_python
for /f "delims=" %%v in ('%PY% --version') do echo   Dung %%v (lenh: %PY%)

echo [3/4] Tao moi truong .venv va cai thu vien (lan dau mat vai phut)...
if exist "%VPY%" (
  "%VPY%" -c "import sys" >nul 2>nul
  if errorlevel 1 (
    echo   .venv cu bi hong, tao lai.
    rmdir /s /q .venv
  )
)
if not exist "%VPY%" %PY% -m venv .venv
if errorlevel 1 goto fail
"%VPY%" -m pip install --upgrade pip
if errorlevel 1 goto fail
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail

echo [4/4] Sinh file du lieu gia lap...
for %%s in (binh_thuong thieu_nguoi lich_tu_xep) do (
  "%VPY%" -m synthetic.generator --scenario %%s -o data\synthetic\vao_%%s.xlsx
  if errorlevel 1 goto fail
)

echo.
echo XONG. Mo man hinh demo: bam dup app\run.bat (hoac chay app\run.bat trong cua so lenh).
pause
exit /b 0

:fail
echo.
echo CAI DAT CHUA XONG. Copy nguyen van thong bao loi phia tren gui cho Khoi
echo (xem muc 6 trong docs\06_huong_dan_chay_demo.md).
pause
exit /b 1
