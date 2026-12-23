@echo off
setlocal
cd /d "%~dp0"
where docker >nul 2>nul
if errorlevel 1 (
  echo Docker belum tersedia. Instal Docker Desktop, jalankan, lalu buka kembali berkas ini.
  pause
  exit /b 1
)
python setup_tera.py
if errorlevel 1 goto failed
docker compose up --build -d
if errorlevel 1 goto failed
echo.
echo TERA berjalan di http://localhost:3001  (log: docker compose logs -f, berhenti: docker compose down)
pause
exit /b 0
:failed
echo Penyiapan belum berhasil. Pastikan Docker Desktop sudah berjalan dan periksa pesan di atas.
pause
exit /b 1
