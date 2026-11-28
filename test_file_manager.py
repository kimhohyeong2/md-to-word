
import tempfile
import unittest
from pathlib import Path

from file_manager import (
    get_md_files,
    create_output_folder,
    get_output_path,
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


if __name__ == "__main__":
    unittest.main()
