# Quoridor 게임 - 실행 가이드

## 로컬 실행

### (선택) Firebase 설정 파일 만들기 (.env)

Firebase 기능(방 생성/매칭/실시간 동기화)을 붙일 때 사용할 환경변수 파일입니다.

- **가장 쉬운 방법(권장)**:

```powershell
.\scripts\setup_env.ps1
```

- **배치파일로 실행**:

```powershell
.\scripts\setup_env.bat
```

- **수동 생성**:

```powershell
Copy-Item .\config\firebase.env.example .\.env
notepad .\.env
```

`.env`에 Firebase 콘솔의 Web App config 값을 채우고 `USE_FIREBASE=true`로 설정하세요.

### 1. 패키지 설치
```bash
pip install -r requirements.txt
```

### 2. 서버 실행
```bash
python app.py
```

또는 Windows에서:
```bash
run.bat
```

### 3. 브라우저에서 접속
- **같은 컴퓨터**: `http://localhost:5000`
- **다른 컴퓨터**: `http://[서버IP]:5000` (예: `http://192.168.0.140:5000`)

## 다른 컴퓨터에서 접속하기

### 조건
1. **같은 Wi-Fi 네트워크**: 서버 컴퓨터와 클라이언트 컴퓨터가 같은 Wi-Fi에 연결되어 있어야 합니다
2. **방화벽 설정**: Windows 방화벽에서 포트 5000을 허용해야 할 수 있습니다

### 방화벽 설정 (필요한 경우)

Windows 방화벽에서 포트 허용:
1. Windows 설정 → 보안 → Windows Defender 방화벽
2. "고급 설정" 클릭
3. "인바운드 규칙" → "새 규칙"
4. "포트" 선택 → 다음
5. TCP, 특정 로컬 포트: 5000 입력
6. "연결 허용" 선택
7. 모든 프로필에 적용
8. 이름: "Quoridor Game Server"

또는 PowerShell에서:
```powershell
New-NetFirewallRule -DisplayName "Quoridor Game Server" -Direction Inbound -LocalPort 5000 -Protocol TCP -Action Allow
```

## 게임 플레이

1. **서버 컴퓨터**: `python app.py` 실행
2. **모든 플레이어**: 브라우저에서 `http://[서버IP]:5000` 접속
3. **게임 생성**: 한 명이 게임 생성 후 게임 ID 공유
4. **게임 참가**: 나머지 플레이어들이 게임 ID로 참가

## 문제 해결

### 다른 컴퓨터에서 접속이 안 될 때
1. 서버 컴퓨터와 클라이언트 컴퓨터가 같은 Wi-Fi에 연결되어 있는지 확인
2. 서버 컴퓨터의 IP 주소가 올바른지 확인 (`ipconfig` 명령어로 확인)
3. Windows 방화벽에서 포트 5000이 허용되어 있는지 확인
4. 서버가 `host='0.0.0.0'`으로 실행되고 있는지 확인 (이미 설정됨)

### IP 주소 확인 방법
```powershell
ipconfig
```
IPv4 주소를 확인하세요 (예: 192.168.0.140)

