import tempfile
import unittest
from pathlib import Path

from unittest import mock

import zipfile

import msoffcrypto
import py7zr
from docx import Document

from file_manager import (
    get_md_files,
    create_output_folder,
    create_batch_folder,
    get_output_path,
    move_file,
    compress_files,
    encrypt_docx,
)


class TestFileManager(unittest.TestCase):
    def test_invalid_path(self):
        missing_file = self.test_folder / "missing.md"

        with self.assertRaises(FileNotFoundError):
            get_md_files(missing_file)

    def test_invalid_extension(self):
        txt_file = self.test_folder / "test.txt"
        txt_file.touch()

        with self.assertRaises(ValueError):
            get_md_files(txt_file)

    def test_recursive_search(self):
        sub_folder = self.test_folder / "sub"
        sub_folder.mkdir()

        (self.test_folder / "first.md").touch()
        (sub_folder / "second.md").touch()

        files = get_md_files(self.test_folder, recursive=True)

        self.assertEqual(len(files), 2)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_folder = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_get_md_files(self):
        (self.test_folder / "test1.md").touch()
        (self.test_folder / "test2.md").touch()
        (self.test_folder / "test.txt").touch()

        files = get_md_files(self.test_folder)

        self.assertEqual(len(files), 2)

    def test_create_output_folder(self):
        output = self.test_folder / "result"

        result = create_output_folder(output)

        self.assertTrue(result.exists())
        self.assertTrue(result.is_dir())

    def test_get_output_path(self):
        md_file = self.test_folder / "example.md"
        md_file.touch()

        result = get_output_path(md_file, self.test_folder / "result")

        self.assertEqual(result.name, "example.docx")

    def test_duplicate_filename(self):
        md_file = self.test_folder / "example.md"
        md_file.touch()

        output_dir = self.test_folder / "result"
        output_dir.mkdir()
        (output_dir / "example.docx").touch()

        result = get_output_path(md_file, output_dir)

        self.assertEqual(result.name, "example_1.docx")

    def test_batch_folder_shared(self):
        files = []
        for name in ("a.md", "b.md"):
            path = self.test_folder / name
            path.touch()
            files.append(path)

        batch_dir = create_batch_folder(self.test_folder / "result")
        outputs = [get_output_path(f, batch_dir) for f in files]

        self.assertEqual({p.parent for p in outputs}, {batch_dir})

    def test_permission_error(self):
        with mock.patch("file_manager.os.access", return_value=False):
            with self.assertRaises(PermissionError):
                create_output_folder(self.test_folder / "result")

    def test_move_file(self):
        src = self.test_folder / "a.md"
        src.write_text("x")
        moved = move_file(src, self.test_folder / "done")
        self.assertFalse(src.exists())
        self.assertEqual(moved, self.test_folder / "done" / "a.md")

        src.write_text("y")
        self.assertEqual(move_file(src, self.test_folder / "done").name, "a_1.md")

    def test_compress_zip_and_7z(self):
        files = []
        for name in ("a.docx", "b.docx"):
            path = self.test_folder / name
            path.write_text(name)
            files.append(path)

        zip_path = compress_files(files, self.test_folder / "result", "zip")
        with zipfile.ZipFile(zip_path) as zf:
            self.assertEqual(sorted(zf.namelist()), ["a.docx", "b.docx"])

        seven_path = compress_files(files, self.test_folder / "result", "7z")
        with py7zr.SevenZipFile(seven_path) as zf:
            self.assertEqual(sorted(zf.getnames()), ["a.docx", "b.docx"])

    def test_encrypt_docx(self):
        path = self.test_folder / "a.docx"
        Document().save(str(path))
        encrypt_docx(path, "1234")

        with open(path, "rb") as f:
            office = msoffcrypto.OfficeFile(f)
            self.assertTrue(office.is_encrypted())
        self.assertEqual(list(self.test_folder.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
