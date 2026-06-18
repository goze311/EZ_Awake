# EZ Awake

**Version 1.0.0** &nbsp;|&nbsp; Windows · macOS · Linux

A lightweight, cross-platform screen keep-alive utility with a modern dark UI. Prevents your screen from sleeping or locking by simulating periodic user activity.

---

## Features

| Feature | Description |
|---|---|
| **Move interval** | Choose how often to act: 30 sec → 60 min |
| **Action type** | Mouse wiggle or key press (Shift) |
| **Smart idle** | Pauses the countdown while you are actively using the computer |
| **Auto-stop** | Set a 24h clock time to stop automatically |
| **System tray** | Closing the window minimises to tray; colour-coded dot shows state |
| **Session timer** | Tracks total active running time |

---

## Platform Support

| Capability | Windows | macOS | Linux (X11) |
|---|---|---|---|
| Mouse move | ✅ | ✅ | ✅ |
| Key press | ✅ | ✅ * | ✅ |
| Sleep prevention | `SetThreadExecutionState` | `caffeinate -d -i` | — (mouse move is sufficient) |
| Smart idle detection | `GetLastInputInfo` | `ioreg HIDIdleTime` | `xprintidle` |
| System tray | ✅ | ✅ (needs pyobjc) | ✅ (needs libappindicator) |

> \* macOS: Accessibility permission must be granted (System Preferences → Security & Privacy → Accessibility).  
> Linux Wayland is **not** supported by `pyautogui`.

---

## Requirements

### Running from Source

- Python 3.8 or higher
- Install dependencies:

```bash
# All platforms
pip install pyautogui pystray Pillow

# macOS — system tray support
pip install pyobjc-framework-Cocoa pyobjc-framework-Quartz

# Linux — system tray support
sudo apt install gir1.2-ayatanaappindicator3-0.1

# Linux — smart idle support (optional)
sudo apt install xprintidle
```

### Pre-built Binaries

No Python required. Download the binary for your platform from the **Releases** page and run it directly.

| Platform | File |
|---|---|
| Windows | `EZAwake.exe` |
| macOS | `EZAwake.app` |
| Linux | `EZAwake` (binary) |

---

## Running from Source

```bash
git clone <repo-url>
cd EZAwake
pip install pyautogui pystray Pillow
python main.py
```

---

## Usage

1. **Move interval** — select how often the action fires (30 s to 60 min).
2. **Action type** — toggle between *Mouse* (small wiggle) and *Key Press* (Shift tap).
3. **Smart idle** — tick to pause the countdown while you are actively using the keyboard/mouse.
4. **Stop at** — tick and enter a 24h time (e.g. `17:30`) to stop automatically.
5. Click **▶ Start**. Use **⏸ Pause** / **▶ Resume** / **⏹ Stop** as needed.
6. Closing the window minimises to the system tray. Right-click the tray icon to quit.

---

## Building Executables

PyInstaller is used to produce single-file executables.  
> ⚠️ **Each platform must be built on its own OS** — cross-compilation is not supported.

---

### Windows

```bash
# 1. Install dependencies
pip install pyautogui pystray Pillow pyinstaller

# 2. Build
pyinstaller EZ_Awake.spec --clean

# Output: dist\EZAwake.exe
```

---

### macOS

```bash
# 1. Install dependencies
pip install pyautogui pystray Pillow pyinstaller
pip install pyobjc-framework-Cocoa pyobjc-framework-Quartz   # required for system tray

# 2. Build
pyinstaller EZ_Awake.spec --clean

# Output: dist/EZAwake.app
```

**Grant Accessibility permission** (required for mouse/keyboard control):  
System Preferences → Security & Privacy → Privacy → Accessibility → add EZAwake

**Optional — code-sign the app bundle:**
```bash
codesign --deep --force --verify --verbose \
  --sign "Developer ID Application: Your Name" \
  dist/EZAwake.app
```

---

### Linux

```bash
# 1. Install system packages
sudo apt install python3-pip python3-tk        # Debian/Ubuntu
# or: sudo dnf install python3-pip python3-tkinter   # Fedora/RHEL

# 2. Install tray support (optional but recommended)
sudo apt install gir1.2-ayatanaappindicator3-0.1

# 3. Install idle detection support (optional)
sudo apt install xprintidle

# 4. Install Python dependencies
pip install pyautogui pystray Pillow pyinstaller

# 5. Build
pyinstaller EZ_Awake.spec --clean

# Output: dist/EZAwake
chmod +x dist/EZAwake   # make it executable
```

> **Note:** Linux requires X11. Wayland is not supported by `pyautogui`.

---

### Build output locations

| Platform | Output path |
|---|---|
| Windows | `dist\EZAwake.exe` |
| macOS | `dist/EZAwake.app` |
| Linux | `dist/EZAwake` |

---

## Acknowledgements

Built with Python · tkinter · pyautogui · pystray · Pillow

---

## License

MIT
