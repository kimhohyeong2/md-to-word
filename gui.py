import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List

import mistune
from PyQt5 import uic
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QFileDialog, QMainWindow, QMessageBox

from converter import ConversionSettings, MarkdownToDocxConverter
from file_manager import (
    DEFAULT_OUTPUT_DIR,
    compress_files,
    create_batch_folder,
    create_output_folder,
    encrypt_docx,
    get_md_files,
    get_output_path,
    move_file,
)

CONFIG_PATH = Path.home() / ".md2docx_gui_config.json"

ui_path = Path(__file__).with_name("gui.ui")
form_class = uic.loadUiType(str(ui_path))[0]


class ConversionWorker(QThread):
    progress_changed = pyqtSignal(int, int, str)
    log_message = pyqtSignal(str)
    finished_all = pyqtSignal(int, int, str)

    def __init__(self, files: List[str], output_dir: str, settings: ConversionSettings,
                 password: str = "", archive_format: str = "", move_dir: str = ""):
        super().__init__()
        self.files = files
        self.output_dir = output_dir
        self.settings = settings
        self.password = password
        self.archive_format = archive_format
        self.move_dir = move_dir

    def run(self) -> None:
        converter = MarkdownToDocxConverter(self.settings)
        total = len(self.files)
        success_count = 0
        fail_count = 0
        converted: List[Path] = []

        try:
            if total > 1:
                save_dir = create_batch_folder(self.output_dir)
            else:
                save_dir = create_output_folder(self.output_dir)
        except OSError as exc:
            self.log_message.emit(f"  ✖ 저장 폴더를 준비하지 못했습니다: {exc}")
            self.finished_all.emit(0, total, self.output_dir)
            return

        for idx, file_str in enumerate(self.files, start=1):
            file_path = Path(file_str)
            self.progress_changed.emit(idx - 1, total, file_path.name)
            self.log_message.emit(f"[{idx}/{total}] 변환 중: {file_path.name}")

            try:
                output_path = get_output_path(file_path, save_dir)
            except (OSError, ValueError) as exc:
                ok, result_msg, warnings = False, str(exc), []
            else:
                ok, result_msg, warnings = converter.convert_file(file_path, output_path)
            for warn in warnings:
                self.log_message.emit(f"  ⚠ 경고 항목이 있습니다: {warn}")

            if ok:
                try:
                    if self.password:
                        encrypt_docx(result_msg, self.password)
                        self.log_message.emit("  🔒 암호를 걸었습니다.")
                    if self.move_dir:
                        moved = move_file(file_path, self.move_dir)
                        self.log_message.emit(f"  ↪ 원본을 옮겼습니다 → {moved}")
                except Exception as exc:
                    ok, result_msg = False, f"변환은 됐지만 후처리에 실패했습니다: {exc}"

            if ok:
                success_count += 1
                converted.append(Path(result_msg))
                self.log_message.emit(f"  ✔ 완료 항목이 있습니다 → {result_msg}")
            else:
                fail_count += 1
                self.log_message.emit(f"  ✖ 실패 했습니다. 확인이 필요합니다 → ({file_path.name}): {result_msg}")

            self.progress_changed.emit(idx, total, file_path.name)

        if self.archive_format and converted:
            name = converted[0].stem if len(converted) == 1 else save_dir.name
            try:
                archive = compress_files(converted, save_dir / name, self.archive_format)
                for docx in converted:
                    docx.unlink(missing_ok=True)
                self.log_message.emit(f"📦 압축 파일을 만들었습니다 → {archive}")
            except Exception as exc:
                self.log_message.emit(f"  ✖ 압축에 실패했습니다: {exc}")

        self.finished_all.emit(success_count, fail_count, str(save_dir))


class WindowClass(QMainWindow, form_class):
    def __init__(self):
        super().__init__()
        self.setupUi(self)

        self.selected_files: List[str] = []
        self.worker: ConversionWorker = None
        self.txt_output_dir.setText(str(DEFAULT_OUTPUT_DIR))

        self.btn_add_files.clicked.connect(self.on_add_files)
        self.btn_add_folder.clicked.connect(self.on_add_folder)
        self.btn_remove_selected.clicked.connect(self.on_remove_selected)
        self.btn_clear_files.clicked.connect(self.on_clear_files)
        self.btn_change_output.clicked.connect(self.on_change_output_dir)
        self.btn_open_output.clicked.connect(self.on_open_output_dir)
        self.btn_convert.clicked.connect(self.on_start_conversion)
        self.btn_preview.clicked.connect(self.on_preview)
        self.btn_change_move_dir.clicked.connect(self.on_change_move_dir)
        self.btn_save_config.clicked.connect(self.on_save_config)

        self.chk_heading_font.toggled.connect(self.font_combo_heading.setEnabled)
        self.chk_toc.toggled.connect(self.txt_toc_exclude.setEnabled)
        self.chk_password.toggled.connect(self.txt_password.setEnabled)
        self.chk_move_source.toggled.connect(self.txt_move_dir.setEnabled)
        self.chk_move_source.toggled.connect(self.btn_change_move_dir.setEnabled)

        self.setAcceptDrops(True)
        self._load_config()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        added = self.add_paths(paths)
        self.txt_log.append(f"끌어다 놓은 파일 {added}개를 추가했습니다.")

    def add_paths(self, paths: List[str]) -> int:
        md_files: List[Path] = []
        for p in paths:
            try:
                md_files += get_md_files(p, recursive=True)
            except (FileNotFoundError, ValueError) as exc:
                self.txt_log.append(f"건너뜀: {exc}")
        return self._add_unique_files(md_files)

    def _add_unique_files(self, paths: List[Path]) -> int:
        existing = set(self.selected_files)
        added = 0
        for p in paths:
            resolved = str(p.resolve())
            if resolved not in existing and p.suffix.lower() == ".md":
                self.selected_files.append(resolved)
                self.file_list_widget.addItem(resolved)
                existing.add(resolved)
                added += 1
        self.lbl_file_count.setText(f"선택된 파일: {len(self.selected_files)}개")
        return added

    def on_add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "변환할 Markdown 파일 선택",
            str(Path.home()),
            "Markdown Files (*.md);;All Files (*)",
        )
        if files:
            added = self._add_unique_files([Path(f) for f in files])
            self.txt_log.append(f"파일 {added}개가 목록에 추가 되었습니다.")

    def on_add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            "Markdown 파일이 포함된 폴더 선택",
            str(Path.home()),
        )
        if folder:
            md_files = get_md_files(folder, recursive=True)
            if not md_files:
                QMessageBox.information(self, "안내", "선택한 폴더 내에 .md 파일이 없습니다.")
                return
            added = self._add_unique_files(md_files)
            self.txt_log.append(f"폴더에서 {added}개의 .md 파일을 추가 했습니다.")

    def on_remove_selected(self) -> None:
        selected_items = self.file_list_widget.selectedItems()
        if not selected_items:
            return
        for item in selected_items:
            path_str = item.text()
            if path_str in self.selected_files:
                self.selected_files.remove(path_str)
            self.file_list_widget.takeItem(self.file_list_widget.row(item))
        self.lbl_file_count.setText(f"선택된 파일: {len(self.selected_files)}개")

    def on_clear_files(self) -> None:
        self.selected_files.clear()
        self.file_list_widget.clear()
        self.lbl_file_count.setText("선택된 파일: 0개")

    def on_change_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            "저장할 폴더 선택",
            self.txt_output_dir.text() or str(Path.home()),
        )
        if folder:
            self.txt_output_dir.setText(str(Path(folder).resolve()))

    def on_open_output_dir(self) -> None:
        out_path = Path(self.txt_output_dir.text().strip())
        try:
            out_path.mkdir(parents=True, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(str(out_path))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(out_path)])
            else:
                subprocess.Popen(["xdg-open", str(out_path)])
        except Exception as exc:
            QMessageBox.warning(self, "오류", f"결과 폴더를 열 수 없습니다:\n{exc}")

    def on_change_move_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "원본을 옮길 폴더 선택", str(Path.home()))
        if folder:
            self.txt_move_dir.setText(folder)

    def on_preview(self) -> None:
        if not self.selected_files:
            QMessageBox.information(self, "안내", "미리 볼 .md 파일을 먼저 추가해 주세요.")
            return
        row = max(self.file_list_widget.currentRow(), 0)
        md_path = Path(self.selected_files[row])
        try:
            text = MarkdownToDocxConverter().read_markdown(md_path)
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.warning(self, "미리보기 오류", str(exc))
            return

        s = self._gather_settings()
        html = mistune.create_markdown(plugins=["table", "strikethrough"])(text)
        self.txt_preview.setSearchPaths([str(md_path.parent)])
        self.txt_preview.setHtml(f'<div style="font-family:{s.font_name}; font-size:{s.font_size}pt">{html}</div>')
        self.lbl_preview_file.setText(f"미리보기: {md_path.name} (실제 Word 결과와 조금 다를 수 있습니다)")
        self.tab_widget.setCurrentWidget(self.tab_preview)

    def _gather_settings(self) -> ConversionSettings:
        return ConversionSettings(
            font_name=self.font_combo.currentFont().family(),
            font_size=self.spin_font_size.value(),
            line_spacing=self.spin_line_spacing.value(),
            margin_top=self.spin_margin_top.value(),
            margin_bottom=self.spin_margin_bottom.value(),
            margin_left=self.spin_margin_left.value(),
            margin_right=self.spin_margin_right.value(),
            heading_font_name=self.font_combo_heading.currentFont().family() if self.chk_heading_font.isChecked() else "",
            h1_size=self.spin_h1_size.value(),
            h2_size=self.spin_h2_size.value(),
            h3_size=self.spin_h3_size.value(),
            toc_enabled=self.chk_toc.isChecked(),
            toc_exclude=[t.strip() for t in self.txt_toc_exclude.text().split(",") if t.strip()],
        )

    def _save_config(self) -> None:
        try:
            data = {
                "output_dir": self.txt_output_dir.text().strip(),
                "settings": self._gather_settings().to_dict(),
                "archive_format": self.combo_archive.currentIndex(),
                "move_source": self.chk_move_source.isChecked(),
                "move_dir": self.txt_move_dir.text(),
            }
            CONFIG_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def on_save_config(self) -> None:
        self._save_config()
        self.statusbar.showMessage("설정을 저장했습니다. (암호는 저장하지 않습니다)", 3000)

    def closeEvent(self, event) -> None:
        self._save_config()
        event.accept()

    def _load_config(self) -> None:
        if not CONFIG_PATH.is_file():
            return
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if data.get("output_dir"):
                self.txt_output_dir.setText(data["output_dir"])
            if "settings" in data:
                s = ConversionSettings.from_dict(data["settings"])
                self.font_combo.setCurrentFont(QFont(s.font_name))
                self.spin_font_size.setValue(s.font_size)
                self.spin_line_spacing.setValue(s.line_spacing)
                self.spin_margin_top.setValue(s.margin_top)
                self.spin_margin_bottom.setValue(s.margin_bottom)
                self.spin_margin_left.setValue(s.margin_left)
                self.spin_margin_right.setValue(s.margin_right)
                self.chk_heading_font.setChecked(bool(s.heading_font_name))
                if s.heading_font_name:
                    self.font_combo_heading.setCurrentFont(QFont(s.heading_font_name))
                self.spin_h1_size.setValue(s.h1_size)
                self.spin_h2_size.setValue(s.h2_size)
                self.spin_h3_size.setValue(s.h3_size)
                self.chk_toc.setChecked(s.toc_enabled)
                self.txt_toc_exclude.setText(", ".join(s.toc_exclude))
            self.combo_archive.setCurrentIndex(int(data.get("archive_format", 0)))
            self.txt_move_dir.setText(data.get("move_dir", ""))
            self.chk_move_source.setChecked(bool(data.get("move_source", False)))
        except Exception:
            pass

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.btn_add_files.setEnabled(enabled)
        self.btn_add_folder.setEnabled(enabled)
        self.btn_remove_selected.setEnabled(enabled)
        self.btn_clear_files.setEnabled(enabled)
        self.btn_change_output.setEnabled(enabled)
        self.btn_convert.setEnabled(enabled)
        self.btn_preview.setEnabled(enabled)

    def on_start_conversion(self) -> None:
        if not self.selected_files:
            QMessageBox.warning(self, "파일 선택 오류(미선택)", "변환할 .md 파일을 미리 먼저 추가해 주세요.")
            return

        output_dir = self.txt_output_dir.text().strip()
        if not output_dir:
            QMessageBox.warning(self, "경로 오류", "저장 폴더를 지정해 주세요.")
            return

        try:
            create_output_folder(output_dir)
        except OSError as exc:
            QMessageBox.warning(self, "저장 폴더 오류", f"저장 폴더를 사용할 수 없습니다.\n다른 폴더를 선택해 주세요.\n\n{exc}")
            return

        password = self.txt_password.text() if self.chk_password.isChecked() else ""
        if self.chk_password.isChecked() and not password:
            QMessageBox.warning(self, "암호 오류", "암호를 입력하거나 [암호 걸기]를 꺼 주세요.")
            return

        move_dir = self.txt_move_dir.text().strip() if self.chk_move_source.isChecked() else ""
        if self.chk_move_source.isChecked() and not move_dir:
            QMessageBox.warning(self, "폴더 오류", "원본을 옮길 폴더를 선택하거나 [원본 옮기기]를 꺼 주세요.")
            return
        if move_dir:
            answer = QMessageBox.question(
                self, "원본 옮기기 확인",
                f"변환에 성공한 원본 .md 파일을 아래 폴더로 옮깁니다.\n(원래 위치에서는 사라집니다)\n\n{move_dir}\n\n계속할까요?")
            if answer != QMessageBox.Yes:
                return

        archive_format = {1: "zip", 2: "7z"}.get(self.combo_archive.currentIndex(), "")

        settings = self._gather_settings()

        self._set_controls_enabled(False)
        self.progress_bar.setMaximum(len(self.selected_files))
        self.progress_bar.setValue(0)
        self.txt_log.clear()
        self.lbl_status.setText("변환 작업 진행 중 . . .")

        self.worker = ConversionWorker(list(self.selected_files), output_dir, settings,
                                       password, archive_format, move_dir)
        self.worker.progress_changed.connect(self.on_progress_changed)
        self.worker.log_message.connect(self.txt_log.append)
        self.worker.finished_all.connect(self.on_conversion_finished)
        self.worker.start()

    def on_progress_changed(self, current: int, total: int, filename: str) -> None:
        self.progress_bar.setValue(current)
        self.lbl_status.setText(f"변환 중 ({current}/{total}): {filename}")

    def on_conversion_finished(self, success_count: int, fail_count: int, output_dir: str) -> None:
        self._set_controls_enabled(True)
        self.lbl_status.setText(f"완료 (성공: {success_count}건, 실패: {fail_count}건)")

        if fail_count == 0:
            QMessageBox.information(
                self,
                "변환 완료 됨",
                f"총 {success_count}개 파일의 .docx 변환이 완료되었습니다.\n\n저장 위치:\n{output_dir}",
            )
        else:
            QMessageBox.warning(
                self,
                "변환 완료 됨 (일부 오류 발생)",
                f"성공: {success_count}건 / 실패: {fail_count}건\n자세한 오류 내용은 하단의 로그를 확인해 주세요.",
            )


def main(paths: List[str] = None) -> None:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    window = WindowClass()
    window.show()
    if paths and window.add_paths(paths):
        window.on_start_conversion()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
