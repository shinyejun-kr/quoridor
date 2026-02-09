@echo off
cd /d "%~dp0\.."

if not exist "config\firebase.env.example" (
  echo 템플릿 파일을 찾을 수 없습니다: config\firebase.env.example
  pause
  exit /b 1
)

if not exist ".env" (
  copy "config\firebase.env.example" ".env" >nul
  echo .env 파일을 생성했습니다.
) else (
  echo .env 파일이 이미 존재합니다.
)

echo.
echo [다음 작업]
echo 1) .env를 열어 FIREBASE_* 값을 채우세요.
echo 2) USE_FIREBASE=true 로 설정하세요.
echo 3) 저장 후 서버 실행: python app.py
echo.

start notepad ".env"
pause


