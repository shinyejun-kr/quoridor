# Firebase .env 생성/편집 도우미 (Windows PowerShell)
# - .env가 없으면 config/firebase.env.example을 .env로 복사
# - 메모장으로 .env를 열어 사용자가 값을 채우도록 안내

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSCommandPath
$projectRoot = Split-Path -Parent $root
Set-Location $projectRoot

$envPath = Join-Path $projectRoot ".env"
$templatePath = Join-Path $projectRoot "config\firebase.env.example"

if (!(Test-Path $templatePath)) {
  Write-Host "템플릿 파일을 찾을 수 없습니다: $templatePath"
  exit 1
}

if (!(Test-Path $envPath)) {
  Copy-Item $templatePath $envPath
  Write-Host ".env 파일을 생성했습니다: $envPath"
} else {
  Write-Host ".env 파일이 이미 존재합니다: $envPath"
}

Write-Host ""
Write-Host "[다음 작업]"
Write-Host "1) 메모장에서 .env를 열고 FIREBASE_* 값을 채우세요."
Write-Host "2) USE_FIREBASE=true 로 설정하세요."
Write-Host "3) 저장 후 서버를 실행: python app.py"
Write-Host ""

Start-Process notepad $envPath


