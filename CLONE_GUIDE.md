# 원본 저장소 클론 및 코드 참고 가이드

## 방법 1: 직접 클론 (권장)

PowerShell이나 명령 프롬프트에서:

```bash
cd d:\Quoridor
git clone https://github.com/cryer/AlphaZero_Quoridor.git AlphaZero_Quoridor
```

클론 후 원본 코드 확인:
```bash
cd AlphaZero_Quoridor
dir
```

## 방법 2: 수동 다운로드

1. 브라우저에서 https://github.com/cryer/AlphaZero_Quoridor 접속
2. "Code" → "Download ZIP" 클릭
3. 압축 해제 후 `d:\Quoridor\AlphaZero_Quoridor`에 복사

## 원본 코드에서 확인할 파일

원본 저장소에서 다음 파일들을 확인해야 합니다:

1. **게임 로직 파일** (보통 `game.py` 또는 `quoridor.py`)
   - 경로 검증 로직 (`_has_path` 또는 유사한 함수)
   - 벽 배치 검증 로직
   - BFS 알고리즘 구현

2. **게임 규칙 파일**
   - 벽 겹침 체크
   - 플레이어 이동 규칙

## 클론 후 할 일

원본 코드를 확인한 후:
1. 경로 검증 로직 비교
2. 벽 배치 검증 로직 비교
3. 현재 프로젝트에 적용

