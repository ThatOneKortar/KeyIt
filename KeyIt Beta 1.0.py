import sys
import time
import random
import string
from pathlib import Path

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QFileDialog, QDoubleSpinBox,
    QSpinBox, QTextEdit, QGroupBox, QMessageBox, QFormLayout
)
from pynput.keyboard import Controller, Key


keyboard = Controller()

NEARBY_KEYS = {
    'a': 'sqwz', 'b': 'vghn', 'c': 'xdfv', 'd': 'erfcxs', 'e': 'rdsw',
    'f': 'rtgvcd', 'g': 'tyhbvf', 'h': 'yujnbg', 'i': 'uokj', 'j': 'uiknh',
    'k': 'iolmj', 'l': 'opk', 'm': 'njk', 'n': 'bhjm', 'o': 'iplk',
    'p': 'ol', 'q': 'wa', 'r': 'edft', 's': 'awedxz', 't': 'rfgy',
    'u': 'yihj', 'v': 'cfgb', 'w': 'qeas', 'x': 'zsdc', 'y': 'tghu',
    'z': 'asx'
}


def get_typo(char: str) -> str:
    lower = char.lower()
    if lower in NEARBY_KEYS:
        wrong = random.choice(NEARBY_KEYS[lower])
        return wrong.upper() if char.isupper() else wrong
    return random.choice(string.ascii_lowercase)


def type_char(char: str):
    if char == "\n":
        keyboard.press(Key.enter)
        keyboard.release(Key.enter)
    elif char == "\t":
        keyboard.press(Key.tab)
        keyboard.release(Key.tab)
    else:
        keyboard.type(char)


def backspace():
    keyboard.press(Key.backspace)
    keyboard.release(Key.backspace)


class TypingWorker(QThread):
    status = pyqtSignal(str)
    finished = pyqtSignal(str)
    log = pyqtSignal(str)

    def __init__(self, text: str, settings: dict):
        super().__init__()
        self.text = text
        self.settings = settings
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        s = self.settings
        total_chars = len(self.text)
        if total_chars == 0:
            self.finished.emit("Empty file.")
            return

        start_time = time.time()
        chars_processed = 0
        i = 0

        self.status.emit("Typing...")

        while i < len(self.text) and self._is_running:
            char = self.text[i]

            # Permanent skip
            if random.random() < s["skip_chance"]:
                self.log.emit(f"[skipped] {repr(char)}")
                i += 1
                chars_processed += 1
                continue

            # Mistake + fix
            make_mistake = char.isalpha() and random.random() < s["mistake_chance"]

            if make_mistake:
                wrong = get_typo(char)
                type_char(wrong)
                time.sleep(random.uniform(0.18, 0.45))
                backspace()
                time.sleep(random.uniform(0.05, 0.12))
                type_char(char)
            else:
                type_char(char)

            chars_processed += 1
            i += 1

            # Timing
            elapsed = time.time() - start_time
            remaining_time = s["max_time"] - elapsed
            remaining_chars = total_chars - i

            if remaining_chars <= 0 or remaining_time <= 0:
                time.sleep(s["min_delay"])
                continue

            ideal_delay = remaining_time / remaining_chars
            delay = ideal_delay * random.uniform(0.7, 1.35)
            delay = max(s["min_delay"], min(s["max_delay"], delay))

            # Pause only after words
            if char in (" ", "\n", ".", ",", "!", "?", ";", ":"):
                if random.random() < s["word_pause_chance"]:
                    delay += random.uniform(0.35, 1.1)

            time.sleep(delay)

        total_time = time.time() - start_time
        if self._is_running:
            msg = f"Finished in {total_time:.1f}s | Processed {chars_processed} characters"
            self.finished.emit(msg)
        else:
            self.finished.emit("Stopped by user.")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("KeyIT Beta")
        self.setMinimumWidth(560)
        self.worker = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        #File selection
        file_group = QGroupBox("Input File")
        file_layout = QHBoxLayout()
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText("Select a .txt file...")
        browse_btn = QPushButton("Browse")
        browse_btn.clicked.connect(self.browse_file)
        file_layout.addWidget(self.file_edit)
        file_layout.addWidget(browse_btn)
        file_group.setLayout(file_layout)
        layout.addWidget(file_group)

        # ---- Settings ----
        settings_group = QGroupBox("Settings")
        form = QFormLayout()

        # Max Writing Time (minutes)
        self.time_spin = QSpinBox()
        self.time_spin.setRange(1, 180)
        self.time_spin.setValue(20)
        self.time_spin.setSuffix(" min")
        form.addRow("Max Writing Time:", self.time_spin)

        # Skip Chance
        self.skip_spin = QDoubleSpinBox()
        self.skip_spin.setRange(0.0, 0.2)
        self.skip_spin.setSingleStep(0.001)
        self.skip_spin.setDecimals(4)
        self.skip_spin.setValue(0.005)          # 1/200 = 0.005
        form.addRow("Skip Chance (0–1):", self.skip_spin)

        # Min Delay
        self.min_delay_spin = QDoubleSpinBox()
        self.min_delay_spin.setRange(0.01, 1.0)
        self.min_delay_spin.setSingleStep(0.005)
        self.min_delay_spin.setDecimals(3)
        self.min_delay_spin.setValue(0.095)
        self.min_delay_spin.setSuffix(" s")
        form.addRow("Min Delay:", self.min_delay_spin)

        # Max Delay
        self.max_delay_spin = QDoubleSpinBox()
        self.max_delay_spin.setRange(0.05, 2.0)
        self.max_delay_spin.setSingleStep(0.01)
        self.max_delay_spin.setDecimals(3)
        self.max_delay_spin.setValue(0.25)
        self.max_delay_spin.setSuffix(" s")
        form.addRow("Max Delay:", self.max_delay_spin)

        # Mistake Chance
        self.mistake_spin = QDoubleSpinBox()
        self.mistake_spin.setRange(0.0, 0.3)
        self.mistake_spin.setSingleStep(0.005)
        self.mistake_spin.setDecimals(3)
        self.mistake_spin.setValue(0.035)
        form.addRow("Mistake Chance (0–1):", self.mistake_spin)

        # Word Pause Chance
        self.pause_spin = QDoubleSpinBox()
        self.pause_spin.setRange(0.0, 1.0)
        self.pause_spin.setSingleStep(0.01)
        self.pause_spin.setDecimals(2)
        self.pause_spin.setValue(0.42)
        form.addRow("Word Pause Chance (0–1):", self.pause_spin)

        settings_group.setLayout(form)
        layout.addWidget(settings_group)

        # ---- Buttons ----
        btn_layout = QHBoxLayout()
        self.start_btn = QPushButton("Start Typing")
        self.start_btn.clicked.connect(self.start_typing)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_typing)
        btn_layout.addWidget(self.start_btn)
        btn_layout.addWidget(self.stop_btn)
        layout.addLayout(btn_layout)

        # ---- Status ----
        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout.addWidget(self.status_label)

        # ---- Log ----
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setMaximumHeight(150)
        layout.addWidget(self.log_area)

        # Instructions
        info = QLabel(
            "1. Select your .txt file\n"
            "2. Adjust settings if needed\n"
            "3. Click Start → quickly switch to Google Docs and click inside the document"
        )
        info.setStyleSheet("color: #555;")
        layout.addWidget(info)

    def browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Text File", "", "Text Files (*.txt);;All Files (*)"
        )
        if path:
            self.file_edit.setText(path)

    def log(self, text: str):
        self.log_area.append(text)

    def get_settings(self) -> dict:
        return {
            "max_time": self.time_spin.value() * 60,          # convert min → sec
            "skip_chance": self.skip_spin.value(),
            "min_delay": self.min_delay_spin.value(),
            "max_delay": self.max_delay_spin.value(),
            "mistake_chance": self.mistake_spin.value(),
            "word_pause_chance": self.pause_spin.value(),
        }

    def start_typing(self):
        file_path = self.file_edit.text().strip()
        if not file_path:
            QMessageBox.warning(self, "Error", "Please select a text file.")
            return

        path = Path(file_path)
        if not path.exists():
            QMessageBox.warning(self, "Error", f"File not found:\n{file_path}")
            return

        try:
            content = path.read_text(encoding="utf-8")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not read file:\n{e}")
            return

        if not content.strip():
            QMessageBox.warning(self, "Error", "The file is empty.")
            return

        settings = self.get_settings()

        # Basic validation
        if settings["min_delay"] >= settings["max_delay"]:
            QMessageBox.warning(self, "Error", "Min Delay must be smaller than Max Delay.")
            return

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.log_area.clear()
        self.log(f"Loaded {len(content)} characters")
        self.log(f"Settings: {settings}")

        self.status_label.setText("Switch to Google Docs now!")
        self.log("Countdown starting...")

        for sec in range(5, 0, -1):
            self.status_label.setText(f"Starting in {sec}...")
            QApplication.processEvents()
            time.sleep(1)

        self.status_label.setText("Typing...")
        self.worker = TypingWorker(content, settings)
        self.worker.status.connect(self.status_label.setText)
        self.worker.log.connect(self.log)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def stop_typing(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.status_label.setText("Stopping...")

    def on_finished(self, message: str):
        self.status_label.setText(message)
        self.log(message)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.worker = None


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())