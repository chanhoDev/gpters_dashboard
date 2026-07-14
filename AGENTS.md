# Agent Navigation

- 시작점: `README.md`
- 아키텍처: `docs/ARCHITECTURE.md`
- 운영: `docs/OPERATIONS.md`
- 테스트: `docs/VERIFICATION.md`
- 크롤링 구현: `src/gpters_dashboard/`
- 화면 구현: `web/`

## Git workflow

- 기능 개발은 항상 최신 `origin/develop`에서 시작한다.
- 기능 브랜치 이름은 `feature/{숫자}` 형식만 사용한다. 예: `feature/123`.
- 기능 브랜치는 `develop`으로 Pull Request를 생성한다.
- PR 검토자는 저장소 소유자 `@chanhoDev`로 지정한다.
- 사용자가 코드를 확인하고 명시적으로 승인하기 전에는 PR을 병합하지 않는다.
- 자동 병합을 활성화하지 않는다.
