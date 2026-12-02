# md-to-word

마크다운(.md) 파일을 과제 제출용 워드(.docx) 문서로 변환하는 PyQt5 데스크톱 프로그램

파이썬 수업 팀 프로젝트로 만든 프로그램입니다. 마크다운으로 작성한 문서를 글꼴, 여백, 목차가 정리된 Word 파일로 한 번에 바꿔 줍니다. 여러 파일 일괄 변환, 미리보기, 암호 설정, 압축 저장, Windows 우클릭 변환을 지원합니다.

저장소 이름은 `md-to-word`이고, 프로그램 창 제목은 "MD to Word 변환기", Windows 실행 파일 이름은 `MD-to-Word.exe`입니다.

## 목차

- [배경](#배경)
- [설치](#설치)
- [사용법](#사용법)
- [기능](#기능)
- [Windows 설치 파일 만들기](#windows-설치-파일-만들기)
- [테스트](#테스트)
- [프로젝트 구조](#프로젝트-구조)
- [API](#api)
- [관리자](#관리자)
- [기여](#기여)
  - [기여자](#기여자)
- [라이선스](#라이선스)

## 배경

과제나 보고서를 마크다운으로 정리하는 경우가 많지만, 제출은 MS Word 형식을 요구하는 경우가 많습니다. 내용을 Word로 옮기면 제목, 목록, 표, 글꼴, 여백을 매번 직접 다시 맞춰야 합니다. 이 프로그램은 그 과정을 자동으로 처리합니다.

화면은 수업에서 배운 방식대로 Qt Designer로 만든 `.ui` 파일을 `uic.loadUiType()`으로 불러와 구성했습니다.

라이브러리 선택 기준은 다음과 같습니다.

- 라이브러리 외에 별도 프로그램 설치가 필요 없을 것 (배포용 Inno Setup 제외)
- macOS와 Windows에서 모두 동작할 것
- 기존 라이브러리를 우선 활용하고, 기능은 최대한 간단하게 구현할 것

### 같이 보기

- [python-docx](https://pypi.org/project/python-docx/): Word 문서 생성과 서식 적용
- [mistune](https://pypi.org/project/mistune/): 마크다운 문법 분석
- [PyQt5](https://pypi.org/project/PyQt5/): GUI
- [py7zr](https://pypi.org/project/py7zr/): 7z 압축
- [msoffcrypto-tool](https://pypi.org/project/msoffcrypto-tool/): Word 문서 암호 설정
- [PyInstaller](https://pypi.org/project/pyinstaller/): exe 실행 파일 제작
- [Inno Setup](https://jrsoftware.org/isinfo.php): Windows 설치 프로그램 제작

## 설치

Python 3.12를 사용합니다. (3.11~3.13 가능)

```bash
git clone https://github.com/kimhohyeong2/md-to-word.git
cd md-to-word

# Windows
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# macOS
python3.12 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
```

### 의존성

- Python 3.11~3.13 (3.14는 py7zr 설치 불가)
- 화면(`gui.ui`)을 수정하려면 Qt Designer가 필요합니다: `pip install pyqt5designer` (Windows 전용)
- 설치 프로그램을 만들려면 Windows에 Inno Setup이 필요합니다.

## 사용법

```bash
python main.py
```

1. [변환] 탭에서 파일 선택·폴더 선택을 누르거나, 파일·폴더를 창에 끌어다 놓아 .md 파일을 추가합니다.
2. 저장 폴더를 확인합니다. (기본: 홈 폴더의 `result`)
3. [서식] 탭에서 본문·제목 글꼴, 크기, 줄 간격, 여백을 설정합니다.
4. [추가 기능] 탭에서 필요한 옵션을 켭니다.
5. [미리보기]로 결과를 대략 확인하고, [변환 시작]을 누릅니다.

### CLI

파일이나 폴더 경로를 함께 넘기면 창이 열리면서 바로 변환을 시작합니다. Windows 우클릭 메뉴도 이 방식으로 실행됩니다.

```bash
python main.py 보고서.md
python main.py 과제폴더/
```

## 기능

| 기능 | 설명 |
|---|---|
| 마크다운 변환 | 제목, 굵게, 기울임, 취소선, 코드, 링크, 목록, 표, 코드 블록, 인용, 구분선, 이미지 |
| 일괄 변환 | 여러 파일을 변환하면 저장 폴더 안에 날짜_시간 폴더를 만들어 저장 |
| 덮어쓰기 방지 | 같은 이름의 파일이 있으면 `_1`, `_2`를 붙여 저장 |
| 서식 지정 | 본문·제목 글꼴, 제목·부제목·소제목 크기, 줄 간격, 여백 |
| 자동 목차 | 본문에 `[TOC]`를 쓰면 그 자리에, 없으면 맨 위에 목차 삽입. 뺄 제목은 쉼표로 구분 |
| 미리보기 | 변환 전 결과를 미리보기 탭에서 확인 (실제 Word 결과와 조금 다를 수 있음) |
| 암호 걸기 | 변환된 Word 파일에 열기 암호 설정 (암호는 저장하지 않음) |
| 압축 저장 | 결과를 zip 또는 7z 파일로 묶기 |
| 원본 옮기기 | 변환이 끝난 .md 파일을 지정한 폴더로 이동 |
| 드래그 앤 드롭 | 파일이나 폴더를 창에 끌어다 놓아 추가 |
| 우클릭 변환 | Windows에서 .md 파일·폴더 우클릭 → "Word로 변환" |
| 설정 기억 | 마지막 설정을 `~/.md2docx_gui_config.json`에 저장 |

## Windows 설치 파일 만들기

```powershell
python -m PyInstaller --onefile --windowed --name MD-to-Word --add-data "gui.ui;." main.py
```

`--add-data "gui.ui;."`를 빼면 exe가 화면 파일을 찾지 못해 바로 꺼집니다.

그다음 Inno Setup에서 `installer.iss`를 열고 Compile하면 `Output\MD-to-Word-Setup.exe`가 만들어집니다. 설치하면 .md 파일과 폴더의 우클릭 메뉴에 "Word로 변환"이 생기고, 제거하면 메뉴도 함께 지워집니다. Windows 11에서는 "더 많은 옵션 표시" 안에 있습니다.

## 테스트

```bash
python -m unittest test_file_manager test_converter
```

## 프로젝트 구조

```text
md-to-word/
├── main.py              실행 진입점, 우클릭 경로 처리
├── gui.py               화면 동작 (gui.ui 불러오기, 버튼 연결, 변환 작업)
├── gui.ui               Qt Designer 화면 파일
├── converter.py         마크다운 → Word 변환
├── file_manager.py      파일 찾기, 저장 경로, 이동, 압축, 암호
├── installer.iss        Inno Setup 설치 스크립트
├── test_converter.py
├── test_file_manager.py
├── requirements.txt
├── hamsu.md             함수 이름·매개변수 규칙
└── STEP-by-step.md      개발 가이드
```

### 기여자

- [@kimhohyeong2](https://github.com/kimhohyeong2) 김형호: 팀장, 통합, 추가 기능, 배포
- [@minprog900](https://github.com/minprog900) 배정민: 변환 기능, GUI
- [@jmin5050-blip](https://github.com/jmin5050-blip) 신재민: 파일 관리 제작
