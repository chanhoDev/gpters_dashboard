# 기여 및 브랜치 운영 규칙

## 브랜치 구조

- `main`: 검토가 끝난 안정 버전
- `develop`: 다음 변경을 통합하는 기준 브랜치
- `feature/{숫자}`: 새로운 기능을 개발하는 브랜치

기능 브랜치의 `{숫자}`에는 해당 작업 또는 이슈 번호를 사용합니다.

```bash
git fetch origin
git switch develop
git pull --ff-only origin develop
git switch -c feature/123
```

## 커밋

커밋 메시지는 Conventional Commits 형식을 사용합니다.

```text
feat: 기능 설명
fix: 수정 내용
test: 테스트 내용
docs: 문서 변경 내용
chore: 저장소 관리 내용
```

## Pull Request

1. 기능 브랜치를 원격에 push합니다.
2. `feature/{숫자}`에서 `develop`을 대상으로 PR을 생성합니다.
3. 검토자로 `@chanhoDev`를 지정합니다.
4. 테스트 결과와 수동 검증 내용을 PR 본문에 기록합니다.
5. `@chanhoDev`가 코드를 확인하고 명시적으로 승인할 때까지 병합하지 않습니다.
6. 자동 병합은 사용하지 않습니다.

기능 PR 예시:

```text
base: develop
head: feature/123
reviewer: chanhoDev
```

## 검증 명령

PR을 만들기 전에 다음 명령을 실행합니다.

```bash
python3 scripts/check_context_paths.py
python3 -m unittest discover -s tests -p 'test_*.py'
```