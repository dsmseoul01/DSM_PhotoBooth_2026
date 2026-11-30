@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo  DSM 포토부스 설치
echo ============================================
echo.

set "PY="
py -3.12 --version >nul 2>&1 && set "PY=py -3.12"
if not defined PY (
    python --version >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo [오류] Python을 찾을 수 없습니다.
    echo https://www.python.org/downloads/ 에서 Python 3.12 ^(64비트^)를 설치하세요.
    echo 설치 첫 화면에서 "Add python.exe to PATH"를 꼭 체크하세요.
    echo 설치 후 이 파일을 다시 실행하세요.
    echo.
    pause
    exit /b 1
)

echo 사용할 Python:
%PY% --version
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] 가상환경을 만드는 중...
    %PY% -m venv .venv
    if errorlevel 1 goto :fail
) else (
    echo [1/2] 기존 가상환경을 사용합니다.
)

echo [2/2] 필요한 프로그램을 설치하는 중... ^(인터넷 연결 필요, 몇 분 걸릴 수 있음^)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo.
echo ============================================
echo  설치 완료! 이제 "실행.bat"을 더블클릭하세요.
echo ============================================
pause
exit /b 0

:fail
echo.
echo [오류] 설치 중 문제가 발생했습니다. 위 메시지를 확인하세요.
pause
exit /b 1
