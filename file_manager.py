
from pathlib import Path
from datetime import datetime


# 기본 결과 저장 폴더
DEFAULT_OUTPUT_DIR = Path.home() / "result"


def create_output_folder(output_dir=None):
    """결과 저장 폴더를 생성한다."""
    if output_dir is None:
        output_dir = DEFAULT_OUTPUT_DIR

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    return output_dir


def get_md_files(target, recursive=False):
    """파일 또는 폴더에서 Markdown 파일을 찾는다."""
    target = Path(target)

    if not target.exists():
        raise FileNotFoundError(f"경로를 찾을 수 없습니다: {target}")

    if target.is_file():
        if target.suffix.lower() != ".md":
            raise ValueError("Markdown 파일(.md)만 선택할 수 있습니다.")
        return [target]

    if recursive:
        files = target.rglob("*.md")
    else:
        files = target.glob("*.md")

    return sorted(files)


def get_output_path(md_file, output_dir=None, batch=False):
    """Markdown 파일의 Word 결과 저장 경로를 만든다."""
    md_file = Path(md_file)

    if not md_file.exists() or not md_file.is_file():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {md_file}")

    if md_file.suffix.lower() != ".md":
        raise ValueError("Markdown 파일(.md)만 변환할 수 있습니다.")

    output_dir = create_output_folder(output_dir)

    # 여러 파일을 한꺼번에 변환할 때 날짜별 폴더 생성
    if batch:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = output_dir / timestamp
        output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{md_file.stem}.docx"

    # 같은 이름의 파일이 있으면 번호를 붙인다.
    counter = 1
    while output_path.exists():
        output_path = output_dir / f"{md_file.stem}_{counter}.docx"
        counter += 1

    return output_path
