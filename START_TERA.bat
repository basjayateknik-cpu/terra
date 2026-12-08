@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python belum tersedia. Instal Python 3.12 atau lebih baru dan aktifkan Add Python to PATH.
  pause
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo Node.js belum tersedia. Instal Node.js 24, lalu jalankan kembali berkas ini.
  pause
  exit /b 1
)
python setup_tera.py
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.lock.txt
if errorlevel 1 goto failed
pushd frontend
call npm ci
if errorlevel 1 (
  popd
  goto failed
)
popd
python start_local.py
pause
exit /b 0
:failed
echo Penyiapan belum berhasil. Periksa koneksi internet dan pesan di atas.
pause
exit /b 1
