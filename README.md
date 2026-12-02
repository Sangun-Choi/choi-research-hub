# Choi Research Hub

## 1. 개요 및 설계 목적

- 개인 연구 환경에서는 프레젠테이션 링크와 작업 보조 웹 도구를 여러 기기와 브라우저에서 동일한 목록으로 유지하고 즉시 실행해야 하는 요구가 발생함.
- 단일 로컬 HTML 파일을 열거나 브라우저의 `localStorage`에만 데이터를 보관하는 기존 방식만으로는 다른 PC로 이동할 때 목록이 동기화되지 않으며, 도구가 늘어날 때마다 별도 페이지와 저장 방식을 반복 구성해야 하는 한계가 존재함.
- 따라서 정적 웹 호스팅 기반의 공통 연구 도구 허브와 비공개 원격 저장소 자동 동기화 구조가 필요함.
- 본 프로젝트에서는 왼쪽 탭 전환 막대에서 PPT 도서관 화면을 접속 즉시 표시하는 웹 허브를 구축하고, 공개 코드 저장소 `choi-research-hub`와 비공개 데이터 저장소 `choi-research-hub-data`를 분리해 개인 링크 목록을 안전하게 연동하는 시스템을 구현함.

## 2. 시스템 구조 및 파일 구성

- 웹 허브는 정적 파일만으로 동작하는 단일 출처 구조를 취하며, 사용자 인터페이스 계층과 비공개 데이터 저장 계층을 명확히 분리해 구성함.

![Choi Research Hub 아키텍처](docs/architecture.svg)

**[그림 1] Choi Research Hub의 공개 코드 저장소, 브라우저 및 비공개 데이터 저장소 간 연동 구조**

- [그림 1]은 `choi-research-hub`에 호스팅된 웹 모듈이 브라우저의 `localStorage`, 데스크톱 PowerPoint 및 비공개 `choi-research-hub-data` 저장소와 상호작용하는 구조를 나타냄.
- 1단계 진입점인 `index.html`은 왼쪽 세로 탭에서 도구 목록을 정의하는 `shared/tools.js`를 불러와 메인 영역에 배치하며, PPT 도서관을 기본 선택 상태로 즉시 표시함.
- 2단계 도구 화면인 `PptShelf/PptShelf.html`은 카드 목록을 `localStorage`에 즉시 반영해 오프라인 반응성을 유지하고, 카드 클릭 시 `ms-powerpoint` uniform resource identifier (URI) 스킴으로 데스크톱 PowerPoint를 실행함.
- 3단계 동기화 계층인 `shared/gh-sync.js`는 GitHub representational state transfer (REST) application programming interface (API)를 호출해 비공개 `choi-research-hub-data` 저장소의 `ppt-shelf.json` 파일과 양방향으로 목록을 동기화함.

**[표 1] Choi Research Hub를 구성하는 주요 파일과 저장소 역할**

| 구성 요소 | 유형 | 주요 역할 |
| --- | --- | --- |
| `index.html` | 웹 허브 진입점 | 왼쪽 탭 탐색 막대와 도구 전환 프레임 제공 |
| `shared/tools.js` | 도구 레지스트리 | 허브 탭에 표시할 도구 목록과 메타데이터 정의 |
| `shared/gh-sync.js` | 공통 동기화 모듈 | GitHub API 인증, 자동 저장, 충돌 감지 및 설정 모달 제공 |
| `PptShelf/PptShelf.html` | PPT 도서관 웹 애플리케이션 | 프레젠테이션 카드 관리, 그룹 편집, 검색 및 PowerPoint 실행 |
| `PptShelf/index.html` | 경로 리다이렉트 | 하위 디렉터리 경로 접속 시 `PptShelf/PptShelf.html`로 연결 |
| `choi-research-hub` | 공개 GitHub 저장소 | 정적 웹 애플리케이션 코드 호스팅 및 GitHub Pages 제공 |
| `choi-research-hub-data` | 비공개 GitHub 저장소 | 개인 데이터 JavaScript object notation (JSON) 파일 보관 |

- [표 1]은 공개 코드 저장소 `choi-research-hub` 내부의 주요 파일과 비공개 데이터 저장소 `choi-research-hub-data`의 역할 분담을 나타냄.
- `index.html`과 `shared/gh-sync.js`는 동일 출처에서 `BroadcastChannel` 및 `postMessage` 통신으로 동기화 상태를 공유하며, `shared/tools.js`에 항목을 추가해 새 연구 도구를 허브에 편입함.

## 3. 주요 기능 및 동작 방식

- **PPT 도서관 카드 관리 및 실행 기능**
  - `PptShelf/PptShelf.html`은 그룹별 프레젠테이션 카드 목록, 드래그 앤 드롭 순서 변경과 그룹 간 이동, 인라인 그룹 이름 편집, 실시간 제목 검색 및 1단계 실행 취소 기능을 제공함.
  - 카드 클릭 시 저장된 uniform resource locator (URL)을 `ms-powerpoint:ofe|u|` 형식의 URI로 변환해 데스크톱 PowerPoint 편집 모드로 바로 열며, 우클릭 메뉴에서 브라우저 열기, 링크 복사 및 `.url` 바로 가기 파일 저장을 지원함.

- **비공개 저장소 자동 동기화 및 충돌 처리**
  - 목록을 추가, 수정, 삭제하거나 순서를 변경하면 먼저 `localStorage`에 즉시 저장되고, 마지막 변경 시점으로부터 1500 ms 지연 뒤 `shared/gh-sync.js`의 `schedulePush` 함수가 동작해 `ppt-shelf.json` 파일에 자동 커밋함.
  - 연속 편집 시 이미 전송 중인 요청이 있으면 후속 변경분 한 건만 대기열에 유지해 순차 반영하며, 다른 기기에서 먼저 수정해 secure hash algorithm (SHA) 값이 어긋나면 자동 덮어쓰기를 중단하고 충돌 해결 모달을 표시해 원격 버전 불러오기 또는 현재 화면 덮어쓰기 선택을 제공함.
  - 브라우저 탭이 다시 활성화되거나 `index.html` 상에서 설정이 변경되면 원격 최신 JSON을 확인해 로컬 목록과 다를 때만 화면을 갱신함.

- **허브 탭 확장 구조**
  - `shared/tools.js`는 전역 `RESEARCH_TOOLS` 배열에 각 도구의 식별자, 표시 이름, 설명, HTML 경로, 데이터 파일명 및 아이콘 벡터를 선언하는 구조임.
  - `index.html`은 배열에 등록된 순서대로 왼쪽 탭 버튼을 생성하며 URL 해시를 함께 갱신하므로, 새 도구를 추가할 때 허브 본체 코드를 수정하지 않고 탭과 공통 동기화 설정을 그대로 재사용함.

## 4. 초기 설정 및 사용 절차

- **GitHub Pages 접속 및 토큰 발급**
  - 사용자는 GitHub에서 `choi-research-hub-data` 저장소만 접근 대상으로 지정하고 `Contents` 권한을 읽기 및 쓰기로 설정한 fine-grained personal access token (PAT) 1개를 발급함.
  - 웹 브라우저에서 `https://sangun-choi.github.io/choi-research-hub/` 주소로 접속한 뒤, 왼쪽 하단 동기화 버튼 또는 상단 상태 배지를 눌러 발급한 토큰을 입력하고 연결 테스트 및 저장을 실행함.
  - 토큰 입력 화면은 표준 비밀번호 자동완성 속성을 사용해 브라우저 비밀번호 관리자에 저장하며, 저장된 토큰은 `localStorage`의 `crh.github.v1` 키에만 보관되고 외부 코드 저장소에는 기록되지 않음.

- **로컬 보관 및 백업 기능**
  - 토큰을 연결하지 않은 상태에서도 모든 변경 사항은 브라우저의 `localStorage`에 자동 보존되며, 메뉴에서 JSON 백업 파일 내보내기 및 기존 목록과 중복 없는 병합 불러오기를 수행함.
  - 개인 데이터가 포함된 로컬 백업 JSON 파일은 `.gitignore` 규칙으로 공개 저장소 추적 대상에서 제외됨.
