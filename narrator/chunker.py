"""Smart chunking module for narration scripts.

Splits script text by paragraph first, then by sentence (supporting Hindi danda '।',
double danda '॥', and standard punctuation '. ! ?').
Groups sentences into chunks of 3-5 sentences without exceeding max_chars,
and never cuts mid-sentence.
"""

from dataclasses import dataclass, field
import re
from typing import List, Optional


@dataclass
class TextChunk:
    """Represents a discrete audio chunk to be synthesized."""

    chunk_id: int
    text: str
    paragraph_index: int
    is_paragraph_end: bool
    sentences: List[str] = field(default_factory=list)

    @property
    def char_count(self) -> int:
        """Character length of chunk text."""
        return len(self.text)

    @property
    def sentence_count(self) -> int:
        """Number of sentences in chunk."""
        return len(self.sentences)


# Regex pattern to match sentence boundaries.
# Matches:
# - Hindi danda (।) or double danda (॥)
# - Question mark (?) or exclamation mark (!)
# - Period (.) not part of a decimal number (not \d\.\d) or abbreviation
# Followed by optional closing quote/bracket, then whitespace or string end.
_SENTENCE_BOUNDARY_RE = re.compile(
    r"""
    (
        (?:[।॥\?!]|(?<!\d)\.(?!\d))   # Punctuation mark (danda, ?, !, or non-decimal dot)
        [\"\'\”\’\)\]]*              # Optional trailing quotes/brackets
    )
    (?:\s+|$)                        # Followed by whitespace or end of string
    """,
    re.VERBOSE | re.UNICODE,
)


def split_into_sentences(paragraph: str) -> List[str]:
    """Split a single paragraph into discrete sentences.

    Supports Hindi danda (।), double danda (॥), English punctuation (. ! ?),
    dialogue quotes, and prevents splitting on decimal numbers.

    Args:
        paragraph: A single paragraph of cleaned text.

    Returns:
        List of sentences with boundary punctuation retained.
    """
    text = paragraph.strip()
    if not text:
        return []

    sentences: List[str] = []
    last_end = 0

    for match in _SENTENCE_BOUNDARY_RE.finditer(text):
        punct_end = match.end(1)
        sentence = text[last_end:punct_end].strip()
        if sentence:
            sentences.append(sentence)
        last_end = match.end()

    # Any remaining text after the last match
    remainder = text[last_end:].strip()
    if remainder:
        sentences.append(remainder)

    return sentences


def create_chunks(
    text: str,
    max_chars: int = 600,
    min_sentences: int = 1,
    max_sentences: int = 4,
) -> List[TextChunk]:
    """Chunk text into narration-ready segments.

    1. Splits text into paragraphs by double newlines.
    2. Splits each paragraph into sentences.
    3. Groups sentences into chunks of min_sentences to max_sentences,
       respecting max_chars without cutting mid-sentence.
    4. Annotates paragraph end to enable appropriate silence pauses.

    Args:
        text: Cleaned input text.
        max_chars: Maximum character length per chunk (unless a single sentence exceeds it).
        min_sentences: Minimum sentences to target per chunk (default 1).
        max_sentences: Maximum sentences per chunk (default 4, typical 3-5).

    Returns:
        List of TextChunk objects.
    """
    if not text or not text.strip():
        return []

    # Split into paragraphs by double newlines or single newlines that are clearly separated
    raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not raw_paragraphs:
        return []

    chunks: List[TextChunk] = []
    global_chunk_id = 0

    for para_idx, para_text in enumerate(raw_paragraphs):
        sentences = split_into_sentences(para_text)
        if not sentences:
            continue

        curr_sentences: List[str] = []
        curr_len = 0
        para_chunks: List[TextChunk] = []

        for sent in sentences:
            sent_len = len(sent)
            # Projected length if we add this sentence (plus space separator if not first)
            projected_len = curr_len + (sent_len + 1 if curr_len > 0 else sent_len)

            # Check if adding this sentence violates max_chars or max_sentences
            can_add = True
            if curr_sentences:
                if len(curr_sentences) >= max_sentences:
                    can_add = False
                elif projected_len > max_chars:
                    can_add = False

            if can_add:
                curr_sentences.append(sent)
                curr_len = projected_len
            else:
                # Commit current chunk
                chunk_text = " ".join(curr_sentences)
                para_chunks.append(
                    TextChunk(
                        chunk_id=global_chunk_id,
                        text=chunk_text,
                        paragraph_index=para_idx,
                        is_paragraph_end=False,
                        sentences=list(curr_sentences),
                    )
                )
                global_chunk_id += 1
                curr_sentences = [sent]
                curr_len = sent_len

        # Flush remaining sentences for this paragraph
        if curr_sentences:
            chunk_text = " ".join(curr_sentences)
            para_chunks.append(
                TextChunk(
                    chunk_id=global_chunk_id,
                    text=chunk_text,
                    paragraph_index=para_idx,
                    is_paragraph_end=False,
                    sentences=list(curr_sentences),
                )
            )
            global_chunk_id += 1

        # Mark the last chunk of this paragraph
        if para_chunks:
            para_chunks[-1].is_paragraph_end = True
            chunks.extend(para_chunks)

    return chunks

