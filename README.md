---
title: KathaVox Studio
emoji: 🎙️
colorFrom: indigo
colorTo: blue
sdk: gradio
sdk_version: 6.31.0
app_file: app.py
pinned: false
license: mit
---

# 🎙️ KathaVox Studio: YouTube Storytelling TTS & Subtitle Studio

> **By DevRitesh**

A production-quality, open-source Text-to-Speech (TTS) narration engine built for YouTube storytelling channels, documentary creators, and audiobook narrators. 

Takes script text (Hindi, English, or mixed Hinglish), performs intelligent cleaning and sentence-aware chunking, generates natural narration audio with configurable pauses and -16 LUFS loudness normalization, and outputs synchronized **.srt subtitles** ready to import directly into **CapCut**, Premiere Pro, or DaVinci Resolve.

---

## 🌟 Key Features

- **100% Free & Open-Source:** No paid API keys or subscriptions required.
- **Multilingual Support:** First-class support for Hindi (Devanagari, danda `।` and `॥`), English, and Hinglish.
- **Smart Text Cleaning:** Automatically strips markdown syntax, normalizes whitespace, expands Hindi & English abbreviations (e.g. `डॉ.` → `डॉक्टर`, `Dr.` → `Doctor`), and cleans stray punctuation causing glitches or unnatural pauses.
- **Sentence & Paragraph Chunking:** Groups 3–5 sentences per chunk while respecting character limits. **Never cuts mid-sentence**.
- **Natural Narration Timing:** Inserts configurable silence pauses between sentences (default: 300ms) and between paragraphs (default: 600ms) to produce natural story pacing.
- **Loudness Normalization:** Normalizes final audio to **-16 LUFS** (YouTube/podcast broadcast standard).
- **Synchronized Subtitles (SRT):** Extracts native speech boundary events from Edge-TTS or estimates timing with pause compensation, producing CapCut-compatible `.srt` captions.
- **Interruption & Resume Caching:** Synthesized chunks are cached via SHA-256 hash. If network drops or a job is re-run, completed chunks are skipped instantly.
- **Pluggable Working Engines:**
  1. `EdgeTTSEngine` (`edge`, Default): High-quality Microsoft neural voices (`hi-IN-MadhurNeural`, `hi-IN-SwaraNeural`, `en-IN-NeerjaExpressiveNeural`, `en-US-AndrewMultilingualNeural`, `en-US-AvaMultilingualNeural`, `en-GB-RyanNeural`, and more). Supports async concurrency and exponential backoff retry.
  2. `KokoroEngine` (`kokoro`): Local Kokoro-82M neural ONNX runtime (`hf_alpha`, `hm_omega`, `af_heart`, `am_adam`, `bf_emma`, `bm_george`) with zero GPU required.
  3. `GTTSEngine` (`gtts`): Fast, lightweight Google TTS supporting Hindi and multiple English accents.
  4. `OfflineTTSEngine` (`offline`): 100% offline OS native speech synthesizer (`pyttsx3`).
  5. `ParlerTTSEngine` (`parler`, Optional GPU): AI4Bharat Indic-Parler-TTS model via Hugging Face (`torch` lazily loaded).
- **Dual Interfaces:** Full-featured CLI and modern **Gradio Web Studio**.

---

## 📁 Project Structure

```text
voice gen model/
├── narrator/
│   ├── __init__.py           # Package initialization & warnings suppression
│   ├── __main__.py          # CLI entry point (python -m narrator)
│   ├── cli.py               # Command-line interface with argument preprocessor
│   ├── config.py            # YAML configuration loader & validation
│   ├── cleaner.py           # Text cleaning (markdown, abbreviations, punctuation)
│   ├── chunker.py           # Sentence & paragraph chunker (Hindi danda + English)
│   ├── cache.py             # Hash-based chunk audio & metadata caching for resume
│   ├── audio.py             # FFmpeg integration, pauses, -16 LUFS normalization
│   ├── subtitles.py         # Subtitle cues generation, offset shifting & SRT export
│   ├── pipeline.py          # End-to-end orchestration pipeline
│   ├── app_gradio.py        # Interactive Gradio Web Studio UI
│   └── engines/
│       ├── __init__.py      # Engine registry & factory
│       ├── base.py          # Abstract TTSEngine base class & SubtitleCue
│       ├── edge_engine.py   # Async EdgeTTSEngine with concurrency & retry
│       ├── kokoro_engine.py # Local Kokoro-82M ONNX neural engine
│       ├── gtts_engine.py   # Google Speech TTS engine
│       ├── offline_engine.py# Offline OS speech engine (pyttsx3)
│       └── parler_engine.py # Indic-Parler-TTS (lazy torch, CUDA auto-detect)
├── tests/
│   ├── test_cleaner.py      # Cleaner tests (Devanagari, abbreviations, punctuation)
│   ├── test_chunker.py      # Chunker tests (danda, max_chars, paragraphs, mixed)
│   ├── test_subtitles.py    # Subtitle formatting & offset shift tests
│   ├── test_audio.py        # Audio silence, merging & ffmpeg detection tests
│   ├── test_cache.py        # Hash-based cache storage & load tests
│   └── test_engines.py      # Engine factory & lazy-load tests
├── config.yaml              # Default configuration settings
├── requirements.txt         # Core dependencies
├── story.txt                # Sample Hindi mystery story
└── README.md                # Documentation & guides
```

---

## ⚙️ Installation

### 1. Prerequisites
- **Python 3.10+** (tested on Python 3.10, 3.11, 3.12, 3.13)
- **FFmpeg**: Required for audio concatenation and normalization.

#### Installing FFmpeg:
- **Windows:**
  ```powershell
  # Using winget (recommended)
  winget install Gyan.FFmpeg

  # Or using Chocolatey
  choco install ffmpeg
  ```
  *(Note: `imageio-ffmpeg` is included in `requirements.txt` as an automatic fallback on Windows if system FFmpeg is not installed).*
- **macOS:**
  ```bash
  brew install ffmpeg
  ```
- **Linux (Ubuntu/Debian):**
  ```bash
  sudo apt update && sudo apt install -y ffmpeg
  ```

### 2. Install Python Dependencies
```bash
pip install -r requirements.txt
```

---

## 🚀 Quick Start & CLI Usage

### 1. Generate Story Narration & Subtitles
Run the CLI on any script file:
```bash
python -m narrator --input story.txt --engine edge --voice hi-IN-MadhurNeural --rate -5% --output out/story.mp3 --srt
```

Output:
- `out/story.mp3`: Studio-quality narration audio normalized to -16 LUFS.
- `out/story.srt`: Synchronized subtitle file ready for CapCut.

### 2. Preview a Voice
Test how a voice and speed setting sound without generating an entire script:
```bash
python -m narrator --preview "नमस्कार दोस्तों, रहस्यमयी दुनिया में आपका स्वागत है।" --voice hi-IN-MadhurNeural --rate -5%
```
*(Preview audio is saved to `out/preview.mp3`).*

### 3. List Available Voices
List neural voices available for your target language:
```bash
# List all Hindi voices
python -m narrator --list-voices --language hi

# List all English voices
python -m narrator --list-voices --language en
```

Popular Storytelling Voices:
- `hi-IN-MadhurNeural`: Hindi (India) Male — Deep, natural suspenseful storyteller.
- `hi-IN-SwaraNeural`: Hindi (India) Female — Warm, expressive narrator.
- `en-IN-NeerjaNeural`: English (India) Female — Clear Indian accent.
- `en-IN-PrabhatNeural`: English (India) Male — Professional Indian accent.
- `en-US-GuyNeural`: English (US) Male — Deep documentary voice.

### 4. Clear Cache
Purge cached chunk audio files:
```bash
python -m narrator --clear-cache
```

---

## 🎛️ CLI Options Reference

| Flag | Default | Description |
|---|---|---|
| `--input`, `-i` | `None` | Path to input `.txt` script (UTF-8). |
| `--output`, `-o` | `out/story.mp3` | Destination audio file (`.mp3` or `.wav`). |
| `--srt` | `False` | Generate synchronized `.srt` subtitle file. |
| `--srt-output` | `None` | Custom path for `.srt` file (defaults to audio name). |
| `--engine`, `-e` | `edge` | TTS engine (`edge`, `parler`, `kokoro`). |
| `--voice` | `hi-IN-MadhurNeural` | Voice model name. |
| `--rate` | `+0%` | Speech rate/speed (e.g. `-5%`, `-10%`, `+10%`). |
| `--pitch` | `+0Hz` | Voice pitch adjustment (e.g. `+0Hz`, `-5Hz`). |
| `--volume` | `+0%` | Voice volume adjustment (e.g. `+0%`, `-10%`). |
| `--sentence-pause` | `300` | Silence pause between sentences within paragraph (ms). |
| `--paragraph-pause` | `600` | Silence pause between separate paragraphs (ms). |
| `--max-chars` | `600` | Maximum character limit per chunk (never cuts mid-sentence). |
| `--concurrency` | `3` | Max concurrent async network synthesis requests. |
| `--config`, `-c` | `config.yaml` | Path to custom YAML configuration file. |
| `--list-voices` | `False` | List engine voices and exit. |
| `--language` | `None` | Filter voice listing by language code (e.g. `hi`, `en`). |
| `--preview` | `None` | Synthesize a short phrase to `out/preview.mp3` and exit. |
| `--clear-cache` | `False` | Delete cached chunk files and exit. |
| `--verbose`, `-v` | `False` | Enable debug logging output. |

---

## 🌐 Gradio Web Studio UI

For a visual interface with audio player, speed sliders, pause controls, and one-click download buttons:

```bash
python narrator/app_gradio.py
```
Open your browser at `http://127.0.0.1:7860`.

**Features in Web UI:**
- Paste text directly or drag-and-drop a `.txt` file.
- Voice selector dropdown with preset storyteller voices.
- Speed (-50% to +50%) and pause sliders.
- In-browser audio player.
- Instant download buttons for both `.mp3` audio and `.srt` subtitles.

---

## 🎬 Importing into CapCut / Premiere Pro

1. Open **CapCut** (Desktop or Web).
2. Create a new project and import your visual footage.
3. Drag and drop `out/story.mp3` into the audio timeline.
4. Drag and drop `out/story.srt` into the subtitle track (or go to **Text** → **Auto captions / Local captions** → **Import SRT**).
5. All captions will automatically align with the narration audio and pauses without manual adjustment!

---

## ⚡ Running Parler-TTS on Google Colab or Kaggle (GPU)

`ai4bharat/indic-parler-tts` requires PyTorch and performs best on an NVIDIA GPU (T4, V100, A100).

### Colab / Kaggle Steps:
1. Open a new notebook and select **Runtime** → **Change runtime type** → **T4 GPU**.
2. Clone or upload the repository:
   ```bash
   !git clone https://github.com/your-username/voice-gen-model.git
   %cd voice-gen-model
   ```
3. Install dependencies including PyTorch and Transformers:
   ```bash
   !pip install -r requirements.txt
   !pip install torch torchvision torchaudio transformers soundfile scipy
   !apt-get install -y ffmpeg
   ```
4. Run synthesis using the Parler engine:
   ```bash
   !python -m narrator --input story.txt --engine parler --output out/story.mp3 --srt
   ```
   *(The engine will automatically detect CUDA and print `GPU detected (Tesla T4)`).*

---

## 🧪 Running Tests

The project includes an extensive test suite verifying text cleaning, abbreviation expansion, Hindi danda sentence splitting, audio pause merging, cache persistence, and engine abstractions:

```bash
pytest
```

---

## 📜 Licensing & Disclaimers

- **Edge-TTS:** Utilizes the open-source `edge-tts` Python library, which communicates with Microsoft Edge's speech services. It is provided for research, personal, and content creation workflows.
- **Indic-Parler-TTS:** Built by AI4Bharat and Hugging Face, released under the **Apache 2.0 License**.
- **Kokoro-82M:** Open-weight model released under the **Apache 2.0 License**.
- **KathaVox Studio:** Released under the **MIT License**.

---

**By DevRitesh**

