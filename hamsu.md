함수 쓰고 추가할 것

hamsu.md - 함수명 규칙

1. converter.py (배정민)

ConversionSettings

* 변환 서식 설정을 담는 클래스
* 항목: font_name(글꼴, 기본 돋움), font_size(글자 크기, 기본 11.0), line_spacing(줄 간격, 기본 1.15), margin_top, margin_bottom, margin_left, margin_right(여백 mm, 기본 20.0)

ConversionSettings.to_dict()

* 설정을 dict로 바꿔 돌려준다. (설정 저장용)

ConversionSettings.from_dict(data)

* 받는 값: dict
* 돌려주는 값: ConversionSettings
* 저장된 설정을 불러온다.

MarkdownToDocxConverter(settings)

* 받는 값: ConversionSettings (생략하면 기본 설정)
* 변환기를 만든다.

MarkdownToDocxConverter.read_markdown(md_path)

* 받는 값: .md 파일 경로
* 돌려주는 값: 파일 내용(문자열)
* utf-8, cp949, euc-kr 순서로 읽는다. 파일이 없으면 FileNotFoundError

MarkdownToDocxConverter.parse_markdown(md_text)

* 받는 값: 마크다운 문자열
* 돌려주는 값: Mistune 분석 결과(list)

MarkdownToDocxConverter.convert_file(md_path, output_dir)

* 받는 값: .md 파일 경로, 저장 폴더
* 돌려주는 값: (성공 여부, 저장 경로 또는 오류 메시지, 경고 목록)
* 저장 폴더에 "원본이름.docx"로 저장한다.

2. file_manager.py (신재민)

DEFAULT_OUTPUT_DIR

* 기본 저장 폴더: 홈 폴더/result

create_output_folder(output_dir=None)

* 받는 값: 폴더 경로 (생략하면 DEFAULT_OUTPUT_DIR)
* 돌려주는 값: 만든 폴더 경로
* 폴더가 없으면 만든다.

get_md_files(target, recursive=False)

* 받는 값: 파일 또는 폴더 경로, 하위 폴더 탐색 여부
* 돌려주는 값: .md 파일 경로 목록
* 경로가 없으면 FileNotFoundError, .md 파일이 아니면 ValueError

get_output_path(md_file, output_dir=None, batch=False)

* 받는 값: .md 파일 경로, 저장 폴더, 일괄 변환 여부
* 돌려주는 값: 저장할 .docx 파일 경로
* batch=True이면 저장 폴더 안에 날짜_시간 폴더를 만든다.
* 같은 이름의 파일이 있으면 _1, _2를 붙인다.

3. gui.py (배정민)

CONFIG_PATH

* 설정 저장 파일: 홈 폴더/.md2docx_gui_config.json

ConversionWorker(files, output_dir, settings)

* 받는 값: 변환할 파일 목록, 저장 폴더, ConversionSettings
* 변환을 별도 스레드에서 실행한다. start()를 부르면 run()이 실행된다.
* 신호: progress_changed(현재, 전체, 파일 이름), log_message(문자열), finished_all(성공 수, 실패 수, 저장 폴더)

MainWindow

* 프로그램 메인 화면

main()

* 프로그램을 실행한다.

4. main.py (김형호)

main()

* 아직 없음

5. 추가 기능 (김형호)

아직 없음. 구현하면서 이 파일에 추가한다.

* 제목·부제목별 서식
* 미리보기
* 자동 목차
* 파일 옮겨서 변환
* 암호 걸기
* zip, 7z 압축
* 우클릭 즉시 변환

6. 아직 연결되지 않은 부분

* gui.py는 file_manager.py의 함수를 쓰지 않는다. 폴더 탐색과 저장 경로를 gui.py가 직접 처리한다.
* gui.py의 기본 저장 폴더는 홈 폴더/Documents/md_to_docx_result로, file_manager.py의 홈 폴더/result와 다르다.
* convert_file()은 같은 이름의 파일이 있으면 덮어쓴다. get_output_path()를 쓰도록 연결해야 한다.
