# Choi Research Hub

## 1. 개요

- 연구 및 실무 환경에서는 클라우드 프레젠테이션 링크와 작업 보조 웹 도구를 여러 기기에서 동일한 목록으로 유지하고 바로 실행해야 하는 요구가 발생함.
- 브라우저의 로컬 저장소인 `localStorage`에만 데이터를 보관하는 단일 파일 도구는 다른 기기로 이동할 때 목록이 연동되지 않으며, 도구가 늘어날 때마다 저장 방식과 화면을 개별 구성해야 하는 한계가 존재함.
- 따라서 별도 서버 운영 없이 정적 웹 호스팅과 사용자 소유의 비공개 원격 저장소를 결합한 공통 도구 허브가 필요함.
- Choi Research Hub는 왼쪽 탭 전환 막대에서 PPT 도서관 화면을 접속 즉시 표시하고, 개인 데이터는 사용자가 지정한 비공개 GitHub 저장소와 자동 동기화하며, 새 정적 웹 도구를 손쉽게 추가할 수 있는 단일 출처 웹 허브를 제공함.

## 2. 저장소 구조 및 동작 방식

- `choi-research-hub` 저장소는 정적 웹 애플리케이션 코드만 호스팅하고, 실제 개인 데이터는 별도의 비공개 GitHub 저장소에 분리 보관하는 구조임.

![Choi Research Hub 동작 구조](docs/architecture.svg)

**[그림 1] Choi Research Hub의 정적 웹 구성 요소, 브라우저 및 비공개 GitHub 저장소 간 연동 구조**

- [그림 1]은 `choi-research-hub`의 웹 파일이 브라우저의 `localStorage`, 데스크톱 PowerPoint 및 비공개 GitHub 저장소와 상호작용하는 구조를 나타냄.
- 1단계 진입점인 `index.html`은 왼쪽 세로 탭에서 도구 목록을 정의하는 `shared/tools.js`를 읽어 메인 영역을 구성하고 PPT 도서관을 즉시 표시함.
- 2단계 도구 화면인 `PptShelf/PptShelf.html`은 카드 목록을 `localStorage`에 즉시 저장하며, 카드 선택 시 `ms-powerpoint` uniform resource identifier (URI) 스킴을 통해 데스크톱 PowerPoint를 실행함.
- 3단계 동기화 계층인 `shared/gh-sync.js`는 GitHub representational state transfer (REST) application programming interface (API)를 통해 비공개 GitHub 저장소의 `ppt-shelf.json` 파일과 양방향 동기화를 수행함.

**[표 1] 저장소 주요 파일 및 디렉터리 구성**

| 경로 | 구분 | 역할 |
| --- | --- | --- |
| `index.html` | 허브 진입점 | 왼쪽 탭 전환 막대, 도구 전환 프레임 및 공통 동기화 버튼 제공 |
| `PptShelf/PptShelf.html` | PPT 도서관 | 프레젠테이션 카드 관리, 그룹 편집, 검색 및 PowerPoint 실행 |
| `shared/tools.js` | 도구 레지스트리 | 왼쪽 탭에 표시할 도구 목록과 메타데이터 정의 |
| `shared/gh-sync.js` | 동기화 모듈 | GitHub API 인증, 자동 저장, 충돌 감지 및 설정 모달 제공 |
| `docs/architecture.svg` | 구조 도식 | 저장소와 브라우저 및 비공개 저장소 간 연동 흐름 시각화 |

- [표 1]은 `choi-research-hub` 저장소를 구성하는 주요 파일과 디렉터리의 역할 분담을 나타냄.
- 허브 외곽 틀과 개별 도구 화면, 도구 등록 목록 및 원격 동기화 계층을 분리해 새 도구를 추가할 때 공통 동기화 기능을 그대로 재사용함.

## 3. 주요 기능

- **허브 탐색 및 즉시 실행**
  - `index.html`은 `shared/tools.js`에 등록된 순서대로 왼쪽 세로 탭을 생성하며 접속과 동시에 첫 번째 도구인 PPT 도서관을 화면에 바로 표시함.
  - 도구 전환 시 uniform resource locator (URL) 해시를 함께 갱신해 특정 도구 화면을 북마크로 직접 여는 동작을 지원함.

- **PPT 도서관**
  - `PptShelf/PptShelf.html`은 그룹별 프레젠테이션 카드 보드, 드래그 앤 드롭 순서 변경 및 그룹 간 이동, 인라인 그룹 이름 편집, `/` 단축키 기반 실시간 제목 검색 및 1단계 실행 취소 기능을 제공함.
  - 카드 클릭 시 저장된 클라우드 URL을 `ms-powerpoint:ofe|u|` 형식의 URI로 변환해 데스크톱 PowerPoint 편집 모드로 바로 열며, 우클릭 메뉴에서 브라우저 열기, 링크 복사 및 `.url` 바로 가기 파일 저장을 지원함.
  - JavaScript object notation (JSON) 형식의 백업 파일 내보내기 및 기존 항목과 중복 없는 병합 불러오기를 지원함.

- **비공개 저장소 동기화**
  - 목록 변경 사항은 `localStorage`에 즉시 반영된 뒤 설정된 비공개 GitHub 저장소에 자동 커밋됨.
  - 원격 파일의 secure hash algorithm (SHA) 값을 비교해 다른 기기에서 먼저 수정된 변경이 감지되면 자동 덮어쓰기를 중단하고, 원격 최신 버전 불러오기 또는 현재 화면 덮어쓰기를 고르는 충돌 해결 모달을 표시함.

## 4. 사용 및 확장 방법

- **실행 및 웹 호스팅**
  - 로컬 환경에서 `index.html` 파일을 웹 브라우저로 바로 열어 단독으로 사용하거나, 저장소를 포크한 뒤 `main` 브랜치 루트를 기준으로 GitHub Pages를 활성화해 hypertext transfer protocol secure (HTTPS) 환경에서 호스팅함.

- **비공개 GitHub 저장소 연동**
  - 데이터 보관용 비공개 GitHub 저장소를 생성하고, 생성한 저장소만 접근 대상으로 지정해 `Contents` 권한을 읽기 및 쓰기로 설정한 fine-grained personal access token (PAT) 1개를 발급함.
  - 웹 허브의 동기화 설정 버튼을 열어 발급한 토큰과 저장소 소유자, 저장소 이름 및 브랜치를 입력한 뒤 연결 테스트 및 저장을 실행함.
  - 입력한 토큰은 브라우저의 `localStorage`에만 저장되며, 토큰을 연결하지 않은 오프라인 또는 단독 환경에서도 모든 목록 편집 및 로컬 백업 기능은 로컬 저장소 기반으로 동작함.

- **새 연구 도구 추가**
  - 새 하위 디렉터리에 독립된 hypertext markup language (HTML) 기반 도구를 배치하고, `shared/tools.js` 내부의 `RESEARCH_TOOLS` 배열에 식별자, 이름, 설명, 경로 및 아이콘을 등록함.
  - 원격 저장소 동기화가 필요한 경우 도구 페이지에서 `shared/gh-sync.js`를 불러와 `ResearchSync.createStore` 함수를 호출해 전용 JSON 데이터 파일을 연결함.
