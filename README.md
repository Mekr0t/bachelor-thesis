# Dobot LLM Controller

A natural language interface for the **Dobot Magician robotic arm**, built as a bachelor's thesis project. Users speak or type commands in Slovak (or English), and an LLM translates them into precise robot movements — including an advanced computer-vision pipeline that picks and places physical letter tiles to spell words.

![The arm spelling the word AUTO from scattered letter tiles](docs/arm-spelling.gif)

*Locating, picking and placing letter tiles to spell a word. Recorded at 4x speed.*

**[Full demo video (1:46)](https://youtu.be/G8qFMYnTFTk)** — movement commands, calibration,
word spelling and scene description. Spoken commands are in Slovak; what the arm does is the
part that matters.

[Thesis (PDF)](thesis.pdf) · [User manual](user_manual.pdf) · [System manual](system_manual.pdf)

---

## Tech Stack

| Layer | Technology |
|---|---|
| **LLM inference** | LM Studio (local, OpenAI-compatible API) — default model: `qwen2.5-7b-instruct` |
| **LLM client** | `openai` Python SDK (pointed at LM Studio) |
| **Speech recognition** | Whisper (`mikr/whisper-small-sk-cv11`) via `transformers` + `torch` |
| **Audio input** | `sounddevice` + `numpy` |
| **Robot SDK** | `DobotDllType` — Python bindings to the official Dobot DLL |
| **Computer vision** | `opencv-python` (`cv2`) for tile and marker detection |
| **OCR** | `pytesseract` (Tesseract) for letter classification |
| **Config** | Python `dataclasses` in `config/settings.py` |
| **Dev tools** | `pytest`, `black` |

---

## Project Structure

```
dobot_mllm/
├── main.py                  # CLI entry point
├── requirements.txt
│
├── config/
│   ├── settings.py          # All configuration (LLM, Dobot, Voice, App)
│   └── prompts.py           # System prompts & tool definitions
│
├── hardware/
│   ├── base_interface.py    # Abstract DobotInterface
│   ├── dobot_real.py        # Real robot (serial via DobotDllType)
│   ├── dobot_mock.py        # Simulator for testing without hardware
│   └── __init__.py          # Factory: create_dobot_interface()
│
├── core/
│   ├── llm_client.py        # LM Studio communication, conversation history
│   ├── command_parser.py    # Routes LLM function calls → robot actions
│   ├── voice_processor.py   # Audio recording + Whisper ASR
│   ├── spell_controller.py  # Orchestrates the tile-spelling pipeline
│   ├── detect_tiles.py      # Tile contour + OCR detection
│   ├── calibration.py       # Pixel → robot coordinate transform
│   ├── image_controller.py  # Photo → MLLM
│   └── spell_word.py        # Pick-and-place execution
│
├── demo/
│   ├── text_demo.py         # Console text UI loop
│   └── voice_demo.py        # Voice UI loop
│
├── utils/
│   └── safety.py            # Position limit & movement validation
│
├── dll/
│   └── DobotDll.h           # Dobot SDK C header
└── DobotDllType.py          # Python DLL bindings
```

---

## Pipeline

### 1. Input

```
Text mode  →  console readline
Voice mode →  sounddevice records audio (silence-detected, max 20 s)
               → Whisper ASR transcribes to text
```

### 2. LLM Processing

The transcribed (or typed) command is sent to LM Studio with:
- A detailed **Slovak-language system prompt** explaining the robot's coordinate system, unit rules, and safety constraints
- **9 tool definitions** the model may call

The LLM returns a conversational reply and/or one or more **function calls**.

### 3. Command Execution (`command_parser.py`)

| Function | Description |
|---|---|
| `move_relative(dx, dy, dz)` | Relative movement (mm) |
| `move_absolute(x, y, z)` | Absolute position (mm) |
| `get_position()` | Read current XYZ |
| `go_home()` | Return to saved home position |
| `set_home()` | Save current position as home |
| `calibrate()` | Run homing sequence |
| `natiahni_sa()` | Execute a predefined stretch sequence |
| `zapni_nasavanie(sekundy)` | Toggle suction cup for N seconds |
| `spell_word(word)` | Advanced: camera + tile placement |

Every movement passes through **safety checks** (`utils/safety.py`) before touching the hardware:
- Position limits: X ±320 mm, Y ±320 mm, Z −100 to +320 mm
- Max single step: 200 mm

### 4. Hardware Layer

```
CommandParser
    │
    ├── DobotReal  (serial port via DobotDllType DLL)
    └── DobotMock  (simulated, prints to console)
```

The factory `create_dobot_interface(use_mock=True/False)` selects the implementation at startup.

### 5. Advanced — Tile Spelling Pipeline

When `spell_word("ROBOT")` is called:

```
1. Robot moves to photo position (3 waypoints)
2. Camera captures image (USB cam index 1)
3. calibration.py detects 4 green corner markers
   → computes linear pixel-to-robot coordinate transform
4. detect_tiles.py finds all letter tiles:
   - Contour detection (HSV color filter + morphology)
   - Corner-marker rotation detection
   - Tesseract OCR on each tile (voted across ±5° rotations)
   → [{letter, x_px, y_px, rotation}, ...]
5. spell_word.py executes pick-and-place for each letter:
   - pixel coords → robot coords (calibration matrix)
   - Move over tile, enable suction, lift
   - Move to placement slot, rotate, place, release suction
6. Robot returns to safe position
```

### 6. Output

The LLM receives the function result and generates a final conversational reply printed to the console.

---

## Quick Start

### Prerequisites

- Python 3.10+
- [LM Studio](https://lmstudio.ai/) running locally with a model loaded (default port `1234`)
- Tesseract OCR installed and on `PATH` — [download here](https://github.com/tesseract-ocr/tesseract)
- Dobot Magician SDK (for real robot mode only)

### Installation

```bash
git clone https://github.com/Mekr0t/bachelor-thesis
cd bachelor-thesis
pip install -r requirements.txt
```

### Running

```bash
# Text mode — simulator (no robot needed)
python main.py --mode text --mock

# Text mode — real robot
python main.py --mode text

# Voice mode — simulator
python main.py --mode voice --mock

# Voice mode — real robot
python main.py --mode voice

# Debug output
python main.py --mode text --mock --debug
```

---

## Configuration (`config/settings.py`)

All settings are plain Python dataclass fields — edit the file directly to change them.

```python
# LLM (LM Studio)
base_url   = "http://localhost:1234/v1"
model_name = "qwen2.5-7b-instruct"
temperature = 0.7
max_tokens  = 1024

# Robot
port     = ""        # serial port, auto-detect if empty
baudrate = 115200

# Voice / ASR
asr_model        = "mikr/whisper-small-sk-cv11"
silence_threshold = 0.01
max_duration_sec  = 20.0

# App
debug        = False
use_mock     = False
enable_voice = True
log_level    = "INFO"
```

---

## Known Limitations

- **Real robot requires the Dobot DLL** — must be obtained from the official Dobot SDK and is not installable via pip
- **Tile spelling requires a USB camera** at device index 1
- **Primary language is Slovak** — system prompts and ASR model are Slovak-optimised
