@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo 아직 설치되지 않았습니다. 먼저 "설치.bat"을 실행하세요.
    pause
    exit /b 1
)

rem QR 사진 받기를 쓰는 경우에만 아래 줄의 rem을 지우고 기기 키를 넣으세요.
rem set "PHOTOBOOTH_DEVICE_KEY=여기에_기기_키"

".venv\Scripts\python.exe" main.py
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo 포토부스가 오류 코드 %EXIT_CODE%로 종료되었습니다. logs 폴더의 로그를 확인하세요.
    pause
)

endlocal & exit /b %EXIT_CODE%
