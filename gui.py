#gui.py

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from converter import ConversionSettings, MarkdownToDocxConverter

CONFIG_PATH = Path.home() / ".md2docx_gui_config.json"


class ConversionWorker(QThread):
    progress_changed = pyqtSignal(int, int, str)
    log_message = pyqtSignal(str)
    finished_all = pyqtSignal(int, int, str)

    def __init__(self, files: List[str], output_dir: str, settings: ConversionSettings):
        super().__init__()
        self.files = files
        self.output_dir = output_dir
        self.settings = settings

    def run(self) -> None:
        converter = MarkdownToDocxConverter(self.settings)
        total = len(self.files)
        success_count = 0
        fail_count = 0

        for idx, file_str in enumerate(self.files, start=1):
            file_path = Path(file_str)
            self.progress_changed.emit(idx - 1, total, file_path.name)
            self.log_message.emit(f"[{idx}/{total}] 변환 중: {file_path.name}")

            ok, result_msg, warnings = converter.convert_file(file_path, Path(self.output_dir))
            for warn in warnings:
                self.log_message.emit(f"  ⚠ 경고 항목이 있습니다: {warn}")

            if ok:
                success_count += 1
                self.log_message.emit(f"  ✔ 완료 항목이 있습니다 → {result_msg}")
            else:
                fail_count += 1
                self.log_message.emit(f"  ✖ 실패 했습니다. 확인이 필요합니다 → ({file_path.name}): {result_msg}")

            self.progress_changed.emit(idx, total, file_path.name)

        self.finished_all.emit(success_count, fail_count, self.output_dir)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("독마스크")
        self.resize(820, 720)

        self.selected_files: List[str] = []
        self.worker: ConversionWorker = None

        self._init_ui()
        self._load_config()

    def _init_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(10)

        file_group = QGroupBox("1. 변환할 마크다운(.md) 파일 목록")
        file_layout = QVBoxLayout(file_group)

        btn_row = QHBoxLayout()
        self.btn_add_files = QPushButton("파일 선택...")
        self.btn_add_folder = QPushButton("폴더 선택...")
        self.btn_remove_selected = QPushButton("선택 삭제")
        self.btn_clear_files = QPushButton("목록 비우기")
        self.lbl_file_count = QLabel("선택된 파일: 0개")
        self.lbl_file_count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        btn_row.addWidget(self.btn_add_files)
        btn_row.addWidget(self.btn_add_folder)
        btn_row.addWidget(self.btn_remove_selected)
        btn_row.addWidget(self.btn_clear_files)
        btn_row.addStretch()
        btn_row.addWidget(self.lbl_file_count)

        self.file_list_widget = QListWidget()
        self.file_list_widget.setSelectionMode(QListWidget.ExtendedSelection)
        self.file_list_widget.setMinimumHeight(140)

        file_layout.addLayout(btn_row)
        file_layout.addWidget(self.file_list_widget)
        main_layout.addWidget(file_group)

        out_group = QGroupBox("2. 저장 경로 설정")
        out_layout = QHBoxLayout(out_group)

        self.txt_output_dir = QLineEdit()
        self.txt_output_dir.setReadOnly(True)
        self.txt_output_dir.setText(str(Path.home() / "Documents" / "md_to_docx_result"))

        self.btn_change_output = QPushButton("저장 경로 변경...")
        self.btn_open_output = QPushButton("결과 폴더 열기")

        out_layout.addWidget(QLabel("저장 폴더:"))
        out_layout.addWidget(self.txt_output_dir, stretch=1)
        out_layout.addWidget(self.btn_change_output)
        out_layout.addWidget(self.btn_open_output)
        main_layout.addWidget(out_group)

        style_group = QGroupBox("3. Word 문서 서식 설정")
        style_grid = QGridLayout(style_group)

        font_form = QFormLayout()
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont("돋움"))

        self.spin_font_size = QDoubleSpinBox()
        self.spin_font_size.setRange(6.0, 72.0)
        self.spin_font_size.setSingleStep(0.5)
        self.spin_font_size.setValue(11.0)
        self.spin_font_size.setSuffix(" pt")

        self.spin_line_spacing = QDoubleSpinBox()
        self.spin_line_spacing.setRange(1.0, 3.0)
        self.spin_line_spacing.setSingleStep(0.05)
        self.spin_line_spacing.setValue(1.15)
        self.spin_line_spacing.setSuffix(" 배")

        font_form.addRow("글꼴:", self.font_combo)
        font_form.addRow("글자 크기:", self.spin_font_size)
        font_form.addRow("줄 간격:", self.spin_line_spacing)

        margin_group = QGroupBox("문서 여백 (mm)")
        margin_grid = QGridLayout(margin_group)

        self.spin_margin_top = self._create_margin_spinbox(20.0)
        self.spin_margin_bottom = self._create_margin_spinbox(20.0)
        self.spin_margin_left = self._create_margin_spinbox(20.0)
        self.spin_margin_right = self._create_margin_spinbox(20.0)

        margin_grid.addWidget(QLabel("위쪽(Top):"), 0, 0)
        margin_grid.addWidget(self.spin_margin_top, 0, 1)
        margin_grid.addWidget(QLabel("아래쪽(Bottom):"), 0, 2)
        margin_grid.addWidget(self.spin_margin_bottom, 0, 3)
        margin_grid.addWidget(QLabel("왼쪽(Left):"), 1, 0)
        margin_grid.addWidget(self.spin_margin_left, 1, 1)
        margin_grid.addWidget(QLabel("오른쪽(Right):"), 1, 2)
        margin_grid.addWidget(self.spin_margin_right, 1, 3)

        style_grid.addLayout(font_form, 0, 0)
        style_grid.addWidget(margin_group, 0, 1)
        style_grid.setColumnStretch(0, 1)
        style_grid.setColumnStretch(1, 1)
        main_layout.addWidget(style_group)

        exec_group = QGroupBox("4. 변환 실행 및 진행 상태")
        exec_layout = QVBoxLayout(exec_group)

        action_row = QHBoxLayout()
        self.lbl_status = QLabel("대기 중")
        self.btn_convert = QPushButton("변환 시작 (.md → .docx)")
        self.btn_convert.setMinimumHeight(38)
        self.btn_convert.setStyleSheet("font-weight: bold; font-size: 13px;")

        action_row.addWidget(self.lbl_status, stretch=1)
        action_row.addWidget(self.btn_convert)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%v / %m (%p%)")

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumHeight(140)
        self.txt_log.setPlaceholderText("변환 로그가 이 곳에 표시 됩니다.")

        exec_layout.addLayout(action_row)
        exec_layout.addWidget(self.progress_bar)
        exec_layout.addWidget(self.txt_log)
        main_layout.addWidget(exec_group)

        self.btn_add_files.clicked.connect(self.on_add_files)
        self.btn_add_folder.clicked.connect(self.on_add_folder)
        self.btn_remove_selected.clicked.connect(self.on_remove_selected)
        self.btn_clear_files.clicked.connect(self.on_clear_files)
        self.btn_change_output.clicked.connect(self.on_change_output_dir)
        self.btn_open_output.clicked.connect(self.on_open_output_dir)
        self.btn_convert.clicked.connect(self.on_start_conversion)

    @staticmethod
    def _create_margin_spinbox(default_val: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(0.0, 100.0)
        spin.setSingleStep(1.0)
        spin.setValue(default_val)
        spin.setSuffix(" mm")
        return spin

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
            md_files = sorted(Path(folder).rglob("*.md"))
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
        out_path.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform.startswith("win"):
                os.startfile(str(out_path))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(out_path)])
            else:
                subprocess.Popen(["xdg-open", str(out_path)])
        except Exception as exc:
            QMessageBox.warning(self, "오류", f"결과 폴더를 열 수 없습니다:\n{exc}")

    def _gather_settings(self) -> ConversionSettings:
        return ConversionSettings(
            font_name=self.font_combo.currentFont().family(),
            font_size=self.spin_font_size.value(),
            line_spacing=self.spin_line_spacing.value(),
            margin_top=self.spin_margin_top.value(),
            margin_bottom=self.spin_margin_bottom.value(),
            margin_left=self.spin_margin_left.value(),
            margin_right=self.spin_margin_right.value(),
        )

    def _save_config(self) -> None:
        try:
            data = {
                "output_dir": self.txt_output_dir.text().strip(),
                "settings": self._gather_settings().to_dict(),
            }
            CONFIG_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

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
        except Exception:
            pass

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.btn_add_files.setEnabled(enabled)
        self.btn_add_folder.setEnabled(enabled)
        self.btn_remove_selected.setEnabled(enabled)
        self.btn_clear_files.setEnabled(enabled)
        self.btn_change_output.setEnabled(enabled)
        self.btn_convert.setEnabled(enabled)

    def on_start_conversion(self) -> None:
        if not self.selected_files:
            QMessageBox.warning(self, "파일 선택 오류(미선택)", "변환할 .md 파일을 미리 먼저 추가해 주세요.")
            return

        output_dir = self.txt_output_dir.text().strip()
        if not output_dir:
            QMessageBox.warning(self, "경로 오류", "저장 폴더를 지정해 주세요.")
            return

        settings = self._gather_settings()
        self._save_config()

        self._set_controls_enabled(False)
        self.progress_bar.setMaximum(len(self.selected_files))
        self.progress_bar.setValue(0)
        self.txt_log.clear()
        self.lbl_status.setText("변환 작업 진행 중 . . .")

        self.worker = ConversionWorker(list(self.selected_files), output_dir, settings)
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


def main() -> None:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
