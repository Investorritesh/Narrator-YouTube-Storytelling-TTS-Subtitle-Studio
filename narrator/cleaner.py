"""Text cleaning and normalization module for TTS narration scripts.

Supports English, Hindi (Devanagari), and mixed Hinglish scripts.
Strips markdown, expands abbreviations, removes stray punctuation and glitches,
and normalizes whitespace.
"""

import re
from typing import Dict, Pattern

# Common English abbreviations mapping (regex pattern -> replacement)
ENGLISH_ABBREVIATIONS: Dict[str, str] = {
    r"\bDr\.(?!\w)": "Doctor",
    r"\bMr\.(?!\w)": "Mister",
    r"\bMrs\.(?!\w)": "Missus",
    r"\bMs\.(?!\w)": "Miss",
    r"\bProf\.(?!\w)": "Professor",
    r"\bvs\.(?!\w)": "versus",
    r"\bvs\b": "versus",
    r"\betc\.(?!\w)": "etcetera",
    r"\be\.g\.(?!\w)": "for example",
    r"\bi\.e\.(?!\w)": "that is",
    r"\bDept\.(?!\w)": "Department",
    r"\bGovt\.(?!\w)": "Government",
    r"\bApprox\.(?!\w)": "Approximately",
    r"\bNo\.(?=\s*\d)": "Number ",
    r"\bSt\.(?=\s+[A-Z])": "Saint ",
}

# Common Hindi / Devanagari abbreviations mapping
HINDI_ABBREVIATIONS: Dict[str, str] = {
    r"डॉ\.(?!\w)": "डॉक्टर",
    r"पं\.(?!\w)": "पंडित",
    r"प्रो\.(?!\w)": "प्रोफेसर",
    r"क्र\.(?!\w)": "क्रमांक",
    r"सं\.(?!\w)": "संख्या",
    r"उ\.प्र\.(?!\w)": "उत्तर प्रदेश",
    r"म\.प्र\.(?!\w)": "मध्य प्रदेश",
    r"कि\.मी\.(?!\w)": "किलोमीटर",
    r"मि\.(?!\w)": "मिनट",
    r"से\.(?!\w)": "सेकंड",
    r"श्री\.(?!\w)": "श्री",
    r"श्रीमती\.(?!\w)": "श्रीमती",
    r"आदि\.(?!\w)": "आदि",
}


def strip_markdown(text: str) -> str:
    """Remove Markdown formatting elements while preserving textual content.

    Args:
        text: Raw text containing potential markdown tags.

    Returns:
        Cleaned text with markdown syntax removed.
    """
    # Remove code blocks
    text = re.sub(r"```[\s\S]*?```", "", text)
    # Remove inline code
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Remove images: ![alt](url) -> alt
    text = re.sub(r"!\[(.*?)\]\(.*?\)", r"\1", text)
    # Remove links: [text](url) -> text
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    # Remove headers (# Title -> Title)
    text = re.sub(r"^[ \t]*#+\s*(.*?)$", r"\1", text, flags=re.MULTILINE)
    # Remove blockquotes (> Quote -> Quote)
    text = re.sub(r"^[ \t]*>\s*(.*?)$", r"\1", text, flags=re.MULTILINE)
    # Remove unordered list bullets (* or - or +)
    text = re.sub(r"^[ \t]*[\*\-\+]\s+", "", text, flags=re.MULTILINE)
    # Remove ordered list numbers (1. or 2.)
    text = re.sub(r"^[ \t]*\d+\.\s+", "", text, flags=re.MULTILINE)
    # Remove bold / italic (**text**, *text*, __text__, _text_)
    text = re.sub(r"(\*\*|__)(.*?)\1", r"\2", text)
    text = re.sub(r"(\*|_)(.*?)\1", r"\2", text)
    # Remove strikethrough (~~text~~)
    text = re.sub(r"~~(.*?)~~", r"\1", text)
    # Remove horizontal rules (---, ***, ___)
    text = re.sub(r"^[ \t]*[-*_]{3,}[ \t]*$", "", text, flags=re.MULTILINE)
    return text


def expand_abbreviations(text: str) -> str:
    """Expand common English and Hindi abbreviations into full spoken forms.

    Args:
        text: Text to expand.

    Returns:
        Text with recognized abbreviations replaced with full words.
    """
    # Expand English abbreviations
    for pattern, replacement in ENGLISH_ABBREVIATIONS.items():
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    # Expand Hindi abbreviations
    for pattern, replacement in HINDI_ABBREVIATIONS.items():
        text = re.sub(pattern, replacement, text)

    return text


def fix_stray_punctuation(text: str) -> str:
    """Fix malformed or stray punctuation that causes unnatural pauses or errors in TTS.

    Args:
        text: Input text.

    Returns:
        Punctuation-normalized text.
    """
    # Normalize curly quotes and accents to clean speech-friendly quotes
    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("‘", "'").replace("’", "'")
    text = text.replace("«", '"').replace("»", '"')

    # Remove unwanted bullet symbols and weird control/decorative characters
    text = re.sub(r"[•●◆■★☆✓✔✕✖▶►]", "", text)

    # Convert Hindi double danda '॥' to single danda '।'
    text = re.sub(r"॥+", "।", text)

    # Collapse multiple consecutive identical punctuation marks
    text = re.sub(r",{2,}", ",", text)
    text = re.sub(r"!{2,}", "!", text)
    text = re.sub(r"\?{2,}", "?", text)
    text = re.sub(r"।{2,}", "।", text)
    text = re.sub(r";{2,}", ";", text)

    # Normalize excessive periods: 4 or more -> single period, exactly 3 -> ellipsis
    text = re.sub(r"\.{4,}", ".", text)

    # Fix space before punctuation (e.g. 'बात ।' -> 'बात।', 'world !' -> 'world!')
    text = re.sub(r"\s+([,;:!\?\.।])", r"\1", text)

    # Ensure space after punctuation when followed by words or letters (both English and Devanagari)
    # Note: Keep trailing quotes intact (e.g. '"नमस्ते!" उसने कहा')
    text = re.sub(r"([,;:!\?\.।])([A-Za-z0-9\u0900-\u097F])", r"\1 \2", text)

    # Clean orphaned or lonely brackets
    text = re.sub(r"[\(\)\[\]\{\}]", " ", text)

    # Clean multiple hyphens / dashes to a single pause dash
    text = re.sub(r"--+", " - ", text)

    return text


def normalize_whitespace(text: str) -> str:
    """Normalize tabs, multiple spaces, and paragraph breaks.

    Preserves double newlines (paragraphs) while eliminating trailing spaces and empty blank lines.

    Args:
        text: Text to normalize.

    Returns:
        Whitespace-normalized text.
    """
    # Replace Windows and old Mac line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Replace tabs and non-breaking spaces with single space
    text = text.replace("\t", " ").replace("\u00A0", " ")

    # Normalize spaces within lines
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(line)
    text = "\n".join(lines)

    # Collapse 3 or more newlines into 2 (clean paragraph separation)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def clean_text(text: str) -> str:
    """Master pipeline for cleaning raw script text for TTS narration.

    Strips markdown, expands abbreviations, fixes stray punctuation,
    and normalizes whitespace.

    Args:
        text: Raw script text.

    Returns:
        Clean, narration-ready script text.
    """
    if not text or not text.strip():
        return ""

    text = strip_markdown(text)
    text = expand_abbreviations(text)
    text = fix_stray_punctuation(text)
    text = normalize_whitespace(text)
    return text

