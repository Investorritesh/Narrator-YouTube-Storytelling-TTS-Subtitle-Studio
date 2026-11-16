"""Interactive Gradio Web UI for Narrator TTS."""

import os
import sys
from pathlib import Path

# Ensure project root is in sys.path for direct execution
_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Optional, Tuple

import gradio as gr

from narrator.config import NarratorConfig
from narrator.pipeline import NarrationPipeline

logger = logging.getLogger(__name__)

POPULAR_VOICES = [
    ("hi-IN-MadhurNeural (Hindi Male - Natural Narrator)", "hi-IN-MadhurNeural"),
    ("hi-IN-SwaraNeural (Hindi Female - Expressive Storyteller)", "hi-IN-SwaraNeural"),
    ("en-IN-NeerjaNeural (Indian English Female - Professional)", "en-IN-NeerjaNeural"),
    ("en-IN-PrabhatNeural (Indian English Male - Clear Accent)", "en-IN-PrabhatNeural"),
    ("en-US-GuyNeural (US English Male - Deep Documentary)", "en-US-GuyNeural"),
    ("en-US-JennyNeural (US English Female - Clear & Engaging)", "en-US-JennyNeural"),
]

SAMPLE_STORY_HINDI = """पुराने शहर की एक सुनसान हवेली में, आधी रात को अजीब सी रोशनी दिखाई देती थी।
गाँव के लोग कहते थे कि उस हवेली में कोई नहीं रहता, फिर भी हर रात किसी के चलने की आहट आती थी।

डॉ. कबीर ने इस रहस्य को सुलझाने की ठानी। उन्होंने अपने साथ एक टॉर्च और एक डायरी ली और हवेली की ओर चल पड़े।
जैसे ही उन्होंने हवेली का भारी लकड़ी का दरवाज़ा धकेला, अंदर का दृश्य देखकर उनके होश उड़ गए!"""


def generate_narration(
    text_input: str,
    file_input: Any,
    engine_choice: str,
    voice_choice: str,
    speed_percent: int,
    pitch_hz: int,
    sentence_pause: int,
    paragraph_pause: int,
) -> Tuple[Optional[str], Optional[str], Optional[str], str]:
    """Generate audio and SRT subtitles from Gradio UI inputs.

    Returns:
        (audio_file_path, srt_file_path, srt_preview_text, status_message)
    """
    script = text_input
    # Prefer uploaded file content if provided
    if file_input is not None:
        file_path = getattr(file_input, "name", None) or str(file_input)
        if isinstance(file_path, str) and os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    script = f.read()
            except UnicodeDecodeError:
                with open(file_path, "r", encoding="utf-8-sig") as f:
                    script = f.read()

    if not script or not script.strip():
        return None, None, None, "⚠️ Please provide some story text or upload a .txt script file."

    # Format rate and pitch
    rate_str = f"{speed_percent:+d}%" if speed_percent != 0 else "+0%"
    pitch_str = f"{pitch_hz:+d}Hz" if pitch_hz != 0 else "+0Hz"

    # Setup config
    out_dir = Path("out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_audio = str(out_dir / "web_story.mp3")
    out_srt = str(out_dir / "web_story.srt")

    config = NarratorConfig(
        engine=engine_choice,
        voice=voice_choice,
        rate=rate_str,
        pitch=pitch_str,
        sentence_pause_ms=sentence_pause,
        paragraph_pause_ms=paragraph_pause,
    )

    try:
        pipeline = NarrationPipeline(config)
        result = pipeline.process_script(
            script_text=script,
            output_audio_path=out_audio,
            generate_srt=True,
            output_srt_path=out_srt,
        )

        srt_content = ""
        if result.srt_path and os.path.exists(result.srt_path):
            with open(result.srt_path, "r", encoding="utf-8") as f:
                srt_content = f.read()

        dur_sec = result.duration_ms / 1000.0
        status = (
            f"✅ **Narration Generated Successfully!**\n\n"
            f"- **Duration:** {dur_sec:.2f} seconds ({result.duration_ms} ms)\n"
            f"- **Chunks:** {result.chunk_count} (Cached reused: {result.cached_chunks_count})\n"
            f"- **Subtitle Cues:** {result.cues_count}\n"
            f"- **Loudness:** Target -16 LUFS applied."
        )

        return result.audio_path, result.srt_path, srt_content, status

    except Exception as e:
        logger.exception("Gradio generation failed")
        return None, None, None, f"❌ Error generating narration: {str(e)}"


def build_app() -> gr.Blocks:
    """Build the Gradio UI interface Blocks application."""
    with gr.Blocks(title="Narrator TTS Studio") as app:
        gr.Markdown(
            """
            # 🎙️ Narrator: YouTube Storytelling TTS Studio
            Transform long Hindi, English, and Hinglish stories into professional narration audio (.mp3)
            with aligned subtitles (.srt) ready to drag-and-drop into **CapCut** or Premiere Pro.
            """
        )

        with gr.Row():
            # Left column: Controls & Script Input
            with gr.Column(scale=3):
                with gr.Tab("✍️ Enter Script"):
                    text_input = gr.Textbox(
                        label="Story Script (Hindi, English, or Hinglish)",
                        value=SAMPLE_STORY_HINDI,
                        lines=10,
                        placeholder="Paste your story text here with Hindi danda (।) or English punctuation...",
                    )

                with gr.Tab("📁 Upload Script File"):
                    file_input = gr.File(
                        label="Upload .txt File (UTF-8)",
                        file_types=[".txt"],
                    )

                with gr.Row():
                    engine_choice = gr.Dropdown(
                        label="TTS Engine",
                        choices=[
                            ("Edge TTS (Free Microsoft Neural)", "edge"),
                            ("Indic-Parler-TTS (Hugging Face GPU)", "parler"),
                            ("Kokoro-82M (Future Stub)", "kokoro"),
                        ],
                        value="edge",
                    )
                    voice_choice = gr.Dropdown(
                        label="Narrator Voice",
                        choices=[(name, val) for name, val in POPULAR_VOICES],
                        value="hi-IN-MadhurNeural",
                    )

                with gr.Row():
                    speed_slider = gr.Slider(
                        label="Speech Speed (%)",
                        minimum=-50,
                        maximum=50,
                        value=0,
                        step=5,
                        info="-5% to -10% gives a natural suspenseful storytelling pace",
                    )
                    pitch_slider = gr.Slider(
                        label="Pitch Adjustment (Hz)",
                        minimum=-20,
                        maximum=20,
                        value=0,
                        step=1,
                    )

                with gr.Row():
                    sentence_pause_slider = gr.Slider(
                        label="Sentence Pause (ms)",
                        minimum=100,
                        maximum=1000,
                        value=300,
                        step=50,
                        info="Pause between sentences within paragraph",
                    )
                    paragraph_pause_slider = gr.Slider(
                        label="Paragraph Pause (ms)",
                        minimum=200,
                        maximum=2000,
                        value=600,
                        step=50,
                        info="Pause between separate paragraphs",
                    )

                generate_btn = gr.Button("🚀 Generate Narration & Subtitles", variant="primary", size="lg")

            # Right column: Output Audio, Subtitles, and Downloads
            with gr.Column(scale=2):
                status_box = gr.Markdown(value="*Click 'Generate Narration' to start...*")

                audio_player = gr.Audio(
                    label="Narration Audio Player",
                    type="filepath",
                    interactive=False,
                )

                with gr.Row():
                    download_audio_btn = gr.File(label="Download MP3 Audio")
                    download_srt_btn = gr.File(label="Download CapCut Subtitles (.srt)")

                srt_preview = gr.Textbox(
                    label="SRT Subtitles Preview",
                    lines=8,
                    interactive=False,
                    placeholder="Subtitles with timestamps will appear here...",
                )

        # Connect button click
        generate_btn.click(
            fn=generate_narration,
            inputs=[
                text_input,
                file_input,
                engine_choice,
                voice_choice,
                speed_slider,
                pitch_slider,
                sentence_pause_slider,
                paragraph_pause_slider,
            ],
            outputs=[
                audio_player,
                download_audio_btn,
                srt_preview,
                status_box,
            ],
        )

        gr.Markdown(
            """
            ---
            ### 💡 Tips for YouTube Creators:
            1. **CapCut Import:** Simply drag the `.mp3` and the `.srt` directly into CapCut. Captions will automatically synchronize with the voice!
            2. **Suspense & Drama:** Set Speech Speed to **-5%** or **-10%** and Paragraph Pause to **700ms** for natural thriller/mystery pacing.
            3. **Resilience:** If network drops midway, re-clicking Generate resumes instantly from the chunk cache!
            """
        )

    return app


def launch(
    server_name: Optional[str] = None,
    server_port: Optional[int] = None,
    share: Optional[bool] = None,
) -> None:
    """Launch the Gradio Web application with environment-aware deployment defaults.

    Args:
        server_name: Host interface ('0.0.0.0' for Docker/Cloud, '127.0.0.1' for local only).
        server_port: Listening port (auto-detects PORT environment variable on PaaS).
        share: Whether to generate a public gradio.live link.
    """
    host = server_name or os.environ.get("SERVER_NAME", "0.0.0.0")
    port = server_port or int(os.environ.get("PORT", "7860"))
    public_share = share if share is not None else (os.environ.get("GRADIO_SHARE", "false").lower() in ("true", "1"))

    app = build_app()
    display_host = "localhost" if host == "0.0.0.0" else host
    print(f"\n🚀 Launching Narrator TTS Studio at http://{display_host}:{port} (binding {host}:{port})\n", flush=True)
    app.launch(server_name=host, server_port=port, share=public_share)


if __name__ == "__main__":
    launch()
