# AI Overlay

A desktop screen-overlay assistant built with Python and the Google Gemini API, packaged for Windows using PyInstaller.

## Features

- **Floating Overlay Window:** Displays a compact, draggable, scrollable, semi-transparent window with full answers and concise explanations for all visible questions at once.
- **Active Monitor Capture:** Automatically captures the screen where your mouse cursor is located and answers every question in order.
- **Language Matching:** Keeps the app interface in English while answering and explaining each question in the same language shown on the screenshot.
- **Reference Document Support:** Auto-loads local `.pdf`, `.txt`, `.md`, and `.csv` files from the app folder, with a `+ Files` button to add materials manually. Falls back to built-in model knowledge with a `[Not in PDF]` tag if a question is not found in your files.
- **Model Switching & Key Management:** Cycle between `gemini-4-neon`, `gemini-4-hydrogen`, and `gemini-3.8-flash` directly from the toolbar and update your API key at any time.
- **Screen Capture Protection:** Uses Windows display affinity (`WDA_EXCLUDEFROMCAPTURE`) so the overlay window stays hidden from screenshots and screen sharing.
- **Simple Hotkey Controls:** Quick single-key triggers for scanning and exiting (works regardless of active keyboard layout).
- **Standalone Build:** Packaged as a Windows executable (`.exe`) via PyInstaller.

## Usage

1. Run the application (via the compiled `.exe` or from source).
2. *(Optional)* Place your `.pdf`, `.txt`, `.md`, or `.csv` reference files in the same folder as the app, or load them with **`+ Files`**.
3. Move your cursor onto the monitor containing the questions and use the hotkeys:
   - **`,` (Comma):** Captures the active monitor and shows answers with brief justifications for all visible questions in the overlay window.
   - **`.` (Period):** Closes the program (you can also click **`✕`** in the top-right corner of the window).

> Note: While the app is running, `,` and `.` act as global hotkeys (ignored when `Ctrl`, `Alt`, or `Win` is held down).

## Quick Start (Windows Executable)

1. Go to the [Releases](https://github.com/Arch1e99/AI-Overlay/releases) section and download the latest `.exe` file.
2. Create a plain text file named `api_key.txt` in the same folder as the `.exe` and paste your Gemini API key inside (or enter it when prompted on first launch).
3. Run the executable.

## Run from Source

### Prerequisites

- Python 3.13
- A Google Gemini API key

### Setup

1. Clone the repository:
   ```bash
   git clone [https://github.com/Arch1e99/AI-Overlay.git](https://github.com/Arch1e99/AI-Overlay.git)
   cd AI-Overlay
   ```

2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure your API key:
   Create a file named `api_key.txt` in the project root (or rename `api_key.example.txt`) and paste your Gemini API key inside.
   > `api_key.txt` is already listed in `.gitignore`.

5. Run the application:
   ```bash
   python overlay_ai_3.py
   ```

## Build Executable (Optional)

To rebuild the standalone Windows executable using the included PyInstaller configuration:

```bash
pyinstaller AI_Overlay.spec
```

The compiled executable will be placed in the `dist/` directory.

## Project Structure

```text
AI-Overlay/
├── overlay_ai_3.py      # Main application source code
├── AI_Overlay.spec      # PyInstaller build configuration
├── requirements.txt     # Python dependencies
├── api_key.example.txt  # Optional placeholder template for the API key
├── .gitignore
└── README.md
```
