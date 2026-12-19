@echo off
setlocal
cd /d "%~dp0"

if /i "%~1"=="--help" (
  echo run.bat         - Faqat shu kompyuterda ochish
  echo run.bat --lan   - Ishonchli Wi-Fi tarmog'idagi telefonlarda ochish
  exit /b 0
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/2] Virtual muhit yaratilmoqda...
  python -m venv .venv
  if errorlevel 1 (
    echo Xatolik: Python topilmadi. python.org dan Python 3.11+ o'rnating.
    pause
    exit /b 1
  )
  echo [2/2] Kutubxonalar o'rnatilmoqda...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\pip.exe" install -r requirements.txt
  if errorlevel 1 (
    echo Xatolik: kutubxonalarni o'rnatib bo'lmadi.
    pause
    exit /b 1
  )
)

set "EDUPREP_HOST=127.0.0.1"
if /i "%~1"=="--lan" (
  echo DIQQAT: LAN rejimida shu tarmoqdagi odamlar parolsiz profillarga kira oladi.
  echo Faqat ishonchli uy Wi-Fi tarmog'ida ishlating. Internetga port ochmang.
  choice /c YN /n /m "Telefon uchun LAN rejimini yoqasizmi? [Y/N] "
  if errorlevel 2 exit /b 0
  set "EDUPREP_HOST=0.0.0.0"
  ".venv\Scripts\python.exe" -c "import ipaddress,socket; ips=socket.gethostbyname_ex(socket.gethostname())[2]; print('\n'.join('Telefon manzili: http://'+ip+':8000' for ip in ips if ipaddress.ip_address(ip).is_private and not ipaddress.ip_address(ip).is_loopback))"
  echo Telefon va kompyuter bir Wi-Fi tarmog'ida bo'lishi kerak.
  echo Windows Firewall ulanishni bloklashi mumkin; sozlamalar avtomatik o'zgartirilmaydi.
  echo Telefon brauzerida mikrofon uchun HTTPS talab qilinishi mumkin.
)

echo.
echo   Joylinks Edu ishga tushmoqda: http://127.0.0.1:8000
echo   To'xtatish uchun bu oynada Ctrl+C bosing.
echo.
start "" powershell -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8000'"
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host %EDUPREP_HOST% --port 8000
pause
