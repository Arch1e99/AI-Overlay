import ctypes
import io
import mimetypes
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, simpledialog

from google import genai
from google.genai import types
import mss
from PIL import Image
from pynput import keyboard, mouse
from pypdf import PdfReader

# Physical Virtual-Key codes for the two keys right next to 'M' (layout-independent)
VK_SCAN_KEY = 0xBC  # ',' (comma) key
VK_QUIT_KEY = 0xBE  # '.' (period) key


class ScreenAssistantOverlay:

    def __init__(self):
        self.is_busy = False
        self.doc_files = []
        self.doc_texts = []

        self.models_cycle = [
            ("gemini-4-neon", "[neon 4.0]", "#c084fc"),
            ("gemini-4-hydrogen", "[H4]", "#38bdf8"),
            ("gemini-3.8-flash", "[3.8]", "#fbbf24"),
        ]
        self.model_idx = 0
        self.model_name = self.models_cycle[0][0]

        self.root = tk.Tk()
        self.root.withdraw()

        api_key = self._load_or_ask_api_key()
        if not api_key:
            self.root.destroy()
            sys.exit(0)

        self.client = self._create_client(api_key)

        # Overlay window configuration
        self.root.deiconify()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.92)
        self.root.configure(bg="#18181b")

        width, height = 500, 340
        screen_w = self.root.winfo_screenwidth()
        self.root.geometry(f"{width}x{height}+{screen_w - width - 20}+20")

        # Top toolbar
        header = tk.Frame(self.root, bg="#27272a", height=26)
        header.pack(fill=tk.X)

        title = tk.Label(
            header,
            text="AI Overlay | , Scan | . Quit",
            bg="#27272a",
            fg="#a1a1aa",
            font=("Segoe UI", 8),
        )
        title.pack(side=tk.LEFT, padx=8)

        close_btn = tk.Label(
            header,
            text="✕",
            bg="#27272a",
            fg="#a1a1aa",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        close_btn.pack(side=tk.RIGHT, padx=(4, 8))
        close_btn.bind("<Button-1>", lambda _: self._quit_app())

        key_btn = tk.Label(
            header,
            text="🔑",
            bg="#27272a",
            fg="#a1a1aa",
            font=("Segoe UI", 8),
            cursor="hand2",
        )
        key_btn.pack(side=tk.RIGHT, padx=4)
        key_btn.bind("<Button-1>", lambda _: self._change_api_key())

        _, label_text, label_color = self.models_cycle[self.model_idx]
        self.model_btn = tk.Label(
            header,
            text=label_text,
            bg="#27272a",
            fg=label_color,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        self.model_btn.pack(side=tk.RIGHT, padx=4)
        self.model_btn.bind("<Button-1>", lambda _: self._toggle_model())

        self.file_btn = tk.Label(
            header,
            text="+ Files",
            bg="#27272a",
            fg="#a3e635",
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        self.file_btn.pack(side=tk.RIGHT, padx=4)
        self.file_btn.bind("<Button-1>", lambda _: self._select_files())

        for widget in (header, title):
            widget.bind("<Button-1>", self._start_move)
            widget.bind("<B1-Motion>", self._on_move)

        # Scrollable output area for multiple questions and explanations
        text_frame = tk.Frame(self.root, bg="#18181b")
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        scrollbar = tk.Scrollbar(text_frame, width=8)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.output_text = tk.Text(
            text_frame,
            bg="#18181b",
            fg="#f4f4f5",
            font=("Segoe UI", 10),
            wrap=tk.WORD,
            bd=0,
            highlightthickness=0,
            yscrollcommand=scrollbar.set,
            state=tk.DISABLED,
        )
        self.output_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.output_text.yview)

        self._set_text("Initializing...")

        self.root.update_idletasks()
        self._hide_from_screen_capture()
        self._register_hotkeys()
        self._auto_load_local_files()

    def _create_client(self, api_key: str) -> genai.Client:
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=45000),
        )

    def _get_app_dir(self) -> str:
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)
        return os.path.dirname(os.path.abspath(__file__))

    def _get_key_path(self) -> str:
        return os.path.join(self._get_app_dir(), "api_key.txt")

    def _load_or_ask_api_key(self) -> str | None:
        env_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if env_key and env_key.isascii():
            return env_key

        key_path = self._get_key_path()
        if os.path.exists(key_path):
            with open(key_path, encoding="utf-8", errors="ignore") as f:
                saved_key = f.read().strip()
                if saved_key and saved_key.isascii():
                    return saved_key

        while True:
            key = simpledialog.askstring(
                "AI Overlay Setup",
                "Paste your GEMINI_API_KEY (ASCII characters only, no spaces):",
                show="*",
                parent=self.root,
            )
            if key is None:
                return None
            clean_key = key.strip()
            if clean_key and clean_key.isascii():
                with open(key_path, "w", encoding="utf-8") as f:
                    f.write(clean_key)
                return clean_key

    def _change_api_key(self):
        key = simpledialog.askstring(
            "Change API Key",
            "Paste your new GEMINI_API_KEY:",
            show="*",
            parent=self.root,
        )
        if key and key.strip():
            clean_key = key.strip()
            if not clean_key.isascii():
                self._set_text(
                    "Error: API key contains non-ASCII characters. Please copy it again."
                )
                return
            with open(self._get_key_path(), "w", encoding="utf-8") as f:
                f.write(clean_key)
            self.client = self._create_client(clean_key)
            self.doc_files = []
            self.doc_texts = []
            self.file_btn.config(text="+ Files")
            self._auto_load_local_files()

    def _toggle_model(self):
        self.model_idx = (self.model_idx + 1) % len(self.models_cycle)
        self.model_name, label_text, label_color = self.models_cycle[
            self.model_idx
        ]
        self.model_btn.config(text=label_text, fg=label_color)

    def _auto_load_local_files(self):
        app_dir = self._get_app_dir()
        supported_ext = (".pdf", ".txt", ".md", ".csv")
        local_files = [
            os.path.join(app_dir, name)
            for name in sorted(os.listdir(app_dir))
            if name.lower().endswith(supported_ext)
        ]
        if local_files:
            self._load_files_async(local_files)
        else:
            self._set_text(
                "Ready (no local PDFs found). Press ',' to scan or '.' to quit."
            )

    def _select_files(self):
        if self.is_busy:
            return
        paths = filedialog.askopenfilenames(
            title="Select reference files",
            filetypes=[
                ("Documents", "*.pdf *.txt *.md *.csv *.html"),
                ("All files", "*.*"),
            ],
        )
        if paths:
            self._load_files_async(list(paths))

    def _extract_text_locally(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower()
        if ext == ".pdf":
            reader = PdfReader(path)
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages).strip()
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read().strip()

    def _load_files_async(self, file_paths: list[str]):
        self.is_busy = True
        self._set_text(f"Scanning documents ({len(file_paths)})...")

        def worker():
            try:
                texts = []
                uploaded_scans = []

                for idx, path in enumerate(file_paths, start=1):
                    extracted = self._extract_text_locally(path)
                    if len(extracted) > 100:
                        texts.append(
                            f"=== Document {idx}: {os.path.basename(path)} ===\n{extracted}"
                        )
                    else:
                        mime_type = (
                            mimetypes.guess_type(path)[0] or "application/pdf"
                        )
                        with open(path, "rb") as f:
                            uploaded = self.client.files.upload(
                                file=f,
                                config={
                                    "mime_type": mime_type,
                                    "display_name": f"scan_doc_{idx}",
                                },
                            )
                            uploaded_scans.append(uploaded)

                self.doc_texts = texts
                self.doc_files = uploaded_scans
                total = len(texts) + len(uploaded_scans)

                self.root.after(
                    0,
                    lambda t=total: self.file_btn.config(text=f"📄 {t}"),
                )
                self._set_text(
                    f"Knowledge base ready ({total} file(s)). Press ',' to scan or '.' to quit."
                )
            except Exception as exc:  # noqa: BLE001
                self._set_text(f"Error reading files: {exc}")
            finally:
                self.is_busy = False

        threading.Thread(target=worker, daemon=True).start()

    def _hide_from_screen_capture(self):
        if sys.platform == "win32":
            try:
                hwnd = (
                    ctypes.windll.user32.GetParent(self.root.winfo_id())
                    or self.root.winfo_id()
                )
                WDA_EXCLUDEFROMCAPTURE = 0x00000011
                ctypes.windll.user32.SetWindowDisplayAffinity(
                    hwnd, WDA_EXCLUDEFROMCAPTURE
                )
            except (AttributeError, OSError):
                pass

    def _start_move(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_move(self, event):
        x = self.root.winfo_x() + (event.x - self._drag_x)
        y = self.root.winfo_y() + (event.y - self._drag_y)
        self.root.geometry(f"+{x}+{y}")

    def _quit_app(self):
        def shutdown():
            try:
                self.root.quit()
                self.root.destroy()
            except tk.TclError:
                pass
            os._exit(0)

        self.root.after(0, shutdown)

    def _register_hotkeys(self):
        modifier_keys = {
            keyboard.Key.ctrl,
            keyboard.Key.ctrl_l,
            keyboard.Key.ctrl_r,
            keyboard.Key.alt,
            keyboard.Key.alt_l,
            keyboard.Key.alt_r,
            keyboard.Key.alt_gr,
            keyboard.Key.cmd,
            keyboard.Key.cmd_l,
            keyboard.Key.cmd_r,
        }
        pressed_modifiers = set()

        def on_press(key):
            if key in modifier_keys:
                pressed_modifiers.add(key)
                return

            if pressed_modifiers:
                return

            vk = getattr(key, "vk", None)
            if vk == VK_SCAN_KEY:
                self._trigger_analysis()
            elif vk == VK_QUIT_KEY:
                self._quit_app()

        def on_release(key):
            pressed_modifiers.discard(key)

        kb_listener = keyboard.Listener(
            on_press=on_press, on_release=on_release
        )
        kb_listener.daemon = True
        kb_listener.start()

    def _get_active_monitor(self, sct) -> dict:
        try:
            mx, my = mouse.Controller().position
            for mon in sct.monitors[1:]:
                if (
                    mon["left"] <= mx < mon["left"] + mon["width"]
                    and mon["top"] <= my < mon["top"] + mon["height"]
                ):
                    return mon
        except Exception:  # noqa: BLE001
            pass
        return sct.monitors[1]

    def _set_text(self, text: str):
        def update():
            self.output_text.config(state=tk.NORMAL)
            self.output_text.delete("1.0", tk.END)
            self.output_text.insert("1.0", text)
            self.output_text.config(state=tk.DISABLED)

        self.root.after(0, update)

    def _trigger_analysis(self):
        if self.is_busy:
            return
        self.is_busy = True
        self._set_text("Scanning screen and analyzing all questions...")
        threading.Thread(target=self._capture_and_ask, daemon=True).start()

    def _build_prompt(self, has_materials: bool) -> str:
        language_rule = (
            "IMPORTANT LANGUAGE RULE: Write every answer and explanation strictly in the exact same "
            "language as each corresponding question on the screenshot (for example: Polish question -> "
            "Polish answer and explanation; Russian question -> Russian answer and explanation; "
            "English question -> English answer and explanation). "
        )
        base_format = (
            "Find ALL questions and test items visible on the screenshot (from top to bottom). "
            "Answer EVERY single one in order, without skipping any (if there are 3 questions, return 3 answers). "
            f"{language_rule}"
            "Separate each question block with one blank line and use this format:\n"
            "1) [Question number or first 3-5 words]\n"
            "-> [Correct option and full answer text]\n"
            "— [Clear, concise 1-2 sentence justification explaining why this answer is correct]"
        )
        if has_materials:
            return (
                f"{base_format}\n\n"
                "FIRST check the attached reference documents for exact answers. "
                "If a question is NOT found in the attached documents, add the tag [Not in PDF] next to its number, "
                "then solve it using your own knowledge."
            )
        return (
            f"{base_format}\n\n"
            "Solve every question accurately using your own knowledge."
        )

    def _capture_and_ask(self):
        try:
            mss_factory = getattr(mss, "MSS", mss.mss)
            with mss_factory() as sct:
                monitor = self._get_active_monitor(sct)
                raw = sct.grab(monitor)
                img = Image.frombytes(
                    "RGB", raw.size, raw.bgra, "raw", "BGRX"
                )

            max_width = 1600
            if img.width > max_width:
                ratio = max_width / img.width
                img = img.resize(
                    (max_width, int(img.height * ratio)),
                    Image.Resampling.LANCZOS,
                )

            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=85)
            jpeg_bytes = buffer.getvalue()

            has_materials = bool(self.doc_texts or self.doc_files)
            prompt = self._build_prompt(has_materials)

            contents = [
                *self.doc_files,
                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                prompt,
            ]
            if self.doc_texts:
                contents.insert(0, "\n\n".join(self.doc_texts))

            models_to_try = list(
                dict.fromkeys(
                    [
                        self.model_name,
                        "gemini-4-hydrogen",
                        "gemini-3.8-flash",
                    ]
                )
            )

            transient_codes = (
                "503",
                "504",
                "429",
                "DEADLINE_EXCEEDED",
                "timed out",
            )

            response = None
            last_exc = None
            for model in models_to_try:
                for attempt in range(2):
                    try:
                        if attempt > 0:
                            self._set_text(f"Retrying request ({model})...")
                        response = self.client.models.generate_content(
                            model=model,
                            contents=contents,
                        )
                        break
                    except Exception as exc:  # noqa: BLE001
                        last_exc = exc
                        err_str = str(exc)
                        if any(code in err_str for code in transient_codes):
                            time.sleep(1.5 * (attempt + 1))
                            continue
                        raise
                if response is not None:
                    break

            if response is None:
                raise last_exc or RuntimeError(
                    "Failed to get a response from the model."
                )

            answer_text = (response.text or "").strip()
            self._set_text(answer_text or "No questions found on screen.")

        except Exception as exc:  # noqa: BLE001
            self._set_text(f"Error: {exc}")
        finally:
            self.is_busy = False

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = ScreenAssistantOverlay()
    app.run()
