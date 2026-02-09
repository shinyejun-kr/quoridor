@echo off
echo ========================================
echo Quoridor 게임 서버 시작
echo ========================================
echo.

cd /d "%~dp0"
echo 현재 디렉토리: %CD%
echo.

REM ------------------------------------------------------------
REM Firebase .env 자동 생성 (처음 실행 시)
REM ------------------------------------------------------------
if not exist ".env" (
    if exist "config\firebase.env.example" (
        echo .env 파일이 없습니다. config\firebase.env.example 을 .env로 복사합니다...
        copy "config\firebase.env.example" ".env" >nul
        echo.
        echo [중요] 이제 .env 파일을 열어 Firebase 값들을 채워주세요.
        echo         (Firebase 콘솔 -> 프로젝트 설정 -> 내 앱 -> Firebase SDK snippet(config))
        echo.
        echo .env 파일을 메모장으로 엽니다...
        start notepad ".env"
        echo.
        echo .env 저장 후 이 창으로 돌아와 아무 키나 누르면 서버를 시작합니다.
        pause >nul
    )
)

echo 패키지 설치 확인 중...
pip install -r requirements.txt
if errorlevel 1 (
    echo 패키지 설치 실패!
    pause
    exit /b 1
)
echo.

echo 서버 시작 중...
echo.
echo ========================================
echo 브라우저에서 다음 URL을 열어주세요:
echo   http://localhost:5000
echo ========================================
echo.
echo 종료하려면 Ctrl+C를 누르세요
echo.
python app.py

pause

