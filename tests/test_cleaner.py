"""Unit tests for the cleaner module."""

import pytest
from narrator.cleaner import (
    clean_text,
    expand_abbreviations,
    fix_stray_punctuation,
    normalize_whitespace,
    strip_markdown,
)


def test_strip_markdown() -> None:
    raw = """# Chapter 1: The Secret
This is **bold** text and *italic* text.
Here is a [link to website](https://example.com) and an image ![alt text](img.png).
> An important quote
- Item 1
- Item 2
1. First
2. Second
```python
print("Hello")
```
Some `code` here.
---
The end."""
    cleaned = strip_markdown(raw)
    assert "#" not in cleaned
    assert "**" not in cleaned
    assert "*italic*" not in cleaned
    assert "https://example.com" not in cleaned
    assert "link to website" in cleaned
    assert "Chapter 1: The Secret" in cleaned
    assert "An important quote" in cleaned
    assert "Item 1" in cleaned
    assert "print" not in cleaned
    assert "code here" in cleaned


def test_expand_english_abbreviations() -> None:
    text = "Dr. Sharma met Mr. Verma and Mrs. Gupta vs. Prof. Smith etc."
    expanded = expand_abbreviations(text)
    assert "Doctor Sharma" in expanded
    assert "Mister Verma" in expanded
    assert "Missus Gupta" in expanded
    assert "versus Professor Smith" in expanded
    assert "etcetera" in expanded


def test_expand_hindi_abbreviations() -> None:
    text = "डॉ. मोहन और पं. नेहरू ने प्रो. शर्मा से बात की। दूरी 10 कि.मी. थी।"
    expanded = expand_abbreviations(text)
    assert "डॉक्टर मोहन" in expanded
    assert "पंडित नेहरू" in expanded
    assert "प्रोफेसर शर्मा" in expanded
    assert "10 किलोमीटर थी" in expanded


def test_fix_stray_punctuation() -> None:
    text = "यह क्या है ?? बहुत अजीब बात है !! उसने कहा , 'हाँ' ... ठीक है ।।"
    fixed = fix_stray_punctuation(text)
    assert "??" not in fixed
    assert "!!" not in fixed
    assert " ।।" not in fixed
    assert " ," not in fixed
    # Single danda without preceding space
    assert "है।" in fixed or "है ।" not in fixed
    assert "है?" in fixed or "है ?" not in fixed


def test_fix_punctuation_spacing_devanagari() -> None:
    text = "रात बहुत गहरी थी।हवेली का दरवाजा खुला था।"
    fixed = fix_stray_punctuation(text)
    assert "थी। हवेली" in fixed


def test_normalize_whitespace() -> None:
    text = "  पहला वाक्य   है।   \n\n\n\n  दूसरा वाक्य   है।  "
    norm = normalize_whitespace(text)
    assert "\n\n\n" not in norm
    assert "   " not in norm
    assert norm == "पहला वाक्य है।\n\nदूसरा वाक्य है।"


def test_clean_text_full_pipeline() -> None:
    raw = """
    ## रहस्यमयी रात
    डॉ. कबीर ने कहा, "यह **खतरनाक** है !!" 
    वहाँ कोई नहीं था , सिर्फ सन्नाटा था।।
    
    क्या आप जानते हैं ??
    """
    cleaned = clean_text(raw)
    assert "##" not in cleaned
    assert "**" not in cleaned
    assert "डॉक्टर कबीर" in cleaned
    assert "खतरनाक" in cleaned
    assert "!!" not in cleaned
    assert "??" not in cleaned
    assert "है!" in cleaned or "है !" not in cleaned
    assert "था।" in cleaned

