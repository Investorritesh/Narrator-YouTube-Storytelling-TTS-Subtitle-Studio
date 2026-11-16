"""Unit tests for the chunker module."""

import pytest
from narrator.chunker import create_chunks, split_into_sentences


def test_split_into_sentences_hindi_danda() -> None:
    text = "हवेली के बाहर घना कोहरा छाया था। हवा में एक अजीब सी ठंडक थी। दूर कहीं किसी उल्लू की आवाज गूंज रही थी।"
    sentences = split_into_sentences(text)
    assert len(sentences) == 3
    assert sentences[0] == "हवेली के बाहर घना कोहरा छाया था।"
    assert sentences[1] == "हवा में एक अजीब सी ठंडक थी।"
    assert sentences[2] == "दूर कहीं किसी उल्लू की आवाज गूंज रही थी।"


def test_split_into_sentences_mixed_punctuation_and_dialogue() -> None:
    text = 'उसने घबराकर पूछा, "वहाँ कौन है?" कोई जवाब नहीं आया! क्या यह सच था?'
    sentences = split_into_sentences(text)
    assert len(sentences) == 3
    assert sentences[0] == 'उसने घबराकर पूछा, "वहाँ कौन है?"'
    assert sentences[1] == "कोई जवाब नहीं आया!"
    assert sentences[2] == "क्या यह सच था?"


def test_split_into_sentences_with_decimals_and_english() -> None:
    text = "प्रोजेक्ट का वर्जन 3.14 जारी हो गया है। इसमें AI और TTS फीचर्स शामिल हैं।"
    sentences = split_into_sentences(text)
    assert len(sentences) == 2
    assert "3.14" in sentences[0]
    assert sentences[1].endswith("शामिल हैं।")


def test_create_chunks_paragraph_grouping() -> None:
    text = """यह पहला पैराग्राफ है। इसमें दो वाक्य हैं।

यह दूसरा पैराग्राफ है। यह बहुत महत्वपूर्ण है। इसमें भी वाक्य हैं।"""
    chunks = create_chunks(text, max_chars=500, max_sentences=4)
    assert len(chunks) == 2
    assert chunks[0].paragraph_index == 0
    assert chunks[0].is_paragraph_end is True
    assert chunks[1].paragraph_index == 1
    assert chunks[1].is_paragraph_end is True


def test_never_cut_mid_sentence() -> None:
    # A single sentence that is longer than max_chars
    long_sentence = "यह एक अत्यधिक लंबा वाक्य है " * 20 + "जिसका अंत यहाँ होता है।"
    assert len(long_sentence) > 300
    chunks = create_chunks(long_sentence, max_chars=100)
    assert len(chunks) == 1
    assert chunks[0].text == long_sentence
    # Ensure it was not truncated
    assert chunks[0].text.endswith("होता है।")


def test_chunk_sentence_count_limit() -> None:
    text = "वाक्य एक। वाक्य दो। वाक्य तीन। वाक्य चार। वाक्य पाँच। वाक्य छह।"
    chunks = create_chunks(text, max_chars=1000, max_sentences=3)
    # 6 sentences with max 3 per chunk -> 2 chunks
    assert len(chunks) == 2
    assert chunks[0].sentence_count == 3
    assert chunks[1].sentence_count == 3
    assert chunks[0].is_paragraph_end is False
    assert chunks[1].is_paragraph_end is True


def test_empty_or_whitespace_input() -> None:
    assert create_chunks("") == []
    assert create_chunks("   \n\n   ") == []

