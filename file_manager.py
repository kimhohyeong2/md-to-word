import os
import shutil
import zipfile
from pathlib import Path
from datetime import datetime

import py7zr
from msoffcrypto.format.ooxml import OOXMLFile


DEFAULT_OUTPUT_DIR = Path.home() / "result"


def create_output_folder(output_dir=None):
    if output_dir is None:
        output_dir = DEFAULT_OUTPUT_DIR

    output_dir = Path(output_dir)
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        raise PermissionError(f"저장 폴더를 만들 권한이 없습니다: {output_dir}")

    if not os.access(output_dir, os.W_OK):
        raise PermissionError(f"저장 폴더에 쓸 권한이 없습니다: {output_dir}")

    return output_dir


def create_batch_folder(output_dir=None):
    output_dir = create_output_folder(output_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return create_output_folder(output_dir / timestamp)


def get_md_files(target, recursive=False):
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


def get_output_path(md_file, output_dir=None):
    md_file = Path(md_file)

    if not md_file.exists() or not md_file.is_file():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {md_file}")

    if md_file.suffix.lower() != ".md":
        raise ValueError("Markdown 파일(.md)만 변환할 수 있습니다.")

    output_dir = create_output_folder(output_dir)

    output_path = output_dir / f"{md_file.stem}.docx"

    counter = 1
    while output_path.exists():
        output_path = output_dir / f"{md_file.stem}_{counter}.docx"
        counter += 1

    return output_path


def _unique_path(path):
    path = Path(path)
    candidate = path
    count = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}_{count}{path.suffix}")
        count += 1
    return candidate


def move_file(src, dest_dir):
    dest_dir = create_output_folder(dest_dir)
    target = _unique_path(dest_dir / Path(src).name)
    shutil.move(str(src), str(target))
    return target


def compress_files(files, archive_path, fmt="zip"):
    archive_path = _unique_path(Path(f"{archive_path}.{fmt}"))

    if fmt == "zip":
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, arcname=Path(f).name)
    elif fmt == "7z":
        with py7zr.SevenZipFile(archive_path, "w") as zf:
            for f in files:
                zf.write(f, arcname=Path(f).name)
    else:
        raise ValueError(f"지원하지 않는 압축 형식입니다: {fmt}")

    return archive_path


def encrypt_docx(docx_path, password):
    docx_path = Path(docx_path)
    temp_path = docx_path.with_name(docx_path.name + ".tmp")

    try:
        with open(docx_path, "rb") as src, open(temp_path, "wb") as dst:
            OOXMLFile(src).encrypt(password, dst)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    os.replace(temp_path, docx_path)
    return docx_path
