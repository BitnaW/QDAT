"""Document loading and sentence parsing for QDAT.

Everything here runs locally: no document text leaves the machine.

Each sentence keeps its character offsets into the extracted text
(`start_char` inclusive, `end_char` exclusive) so that embeddings, codes and
search results can be traced back to their source location. These names match
the `start_char` / `end_char` columns of the `document_chunks` table.
"""

import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import pysbd

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}


class UnsupportedFileTypeError(ValueError):
    """Raised when an uploaded file has an extension we cannot read."""


class EmptyDocumentError(ValueError):
    """Raised when no text could be extracted from a document."""


@dataclass(frozen=True)
class Sentence:
    index: int  # position of the sentence in the document, starting at 0
    text: str
    start_char: int  # offset into the extracted text (inclusive)
    end_char: int  # offset into the extracted text (exclusive)


def extract_text(filename: str, data: bytes) -> str:
    """Return the plain text of an uploaded file based on its extension."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{ext or filename}'. Supported types: {allowed}"
        )

    if ext in {".txt", ".md"}:
        return data.decode("utf-8", errors="replace")

    if ext == ".pdf":
        return extract_pdf_text(data)

    from docx import Document

    doc = Document(BytesIO(data))
    return "\n\n".join(p.text for p in doc.paragraphs)


# A line that starts a list item, such as "• point", "- point", "1. point" or "a) point".
_LIST_ITEM = re.compile(r"^([•▪◦●○\-–*]\s|\(?\d{1,3}[.)]\s|\(?[a-zA-Z][.)]\s)")
_SENTENCE_END = re.compile(r"[.!?:;\"”’)]$")


def extract_pdf_text(data: bytes) -> str:
    """Return a PDF's text as paragraphs, without the PDF's line wrapping.

    PDFs store text line by line (some exporters even one word per line), so
    the raw text breaks every paragraph into many lines. pypdf's layout mode
    keeps the lines as they look on the page, and tidy_pdf_lines() joins the
    lines of each paragraph back together.
    """
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    pages = []
    for page in reader.pages:
        plain = page.extract_text() or ""
        try:
            raw = page.extract_text(extraction_mode="layout") or ""
        except Exception:  # some PDFs break layout mode; plain mode still works
            # Plain mode can put each word on its own line separated by " ".
            raw = re.sub(r" ?\n \n", " ", plain)
        pages.append(_rejoin_split_words(tidy_pdf_lines(raw), plain))
    return _join_pages([p for p in pages if p])


def _word_key(token: str) -> str:
    return re.sub(r"[^\w]", "", token).lower()


def _rejoin_split_words(text: str, plain: str) -> str:
    """Join words that layout mode split, such as "af ford" at an "ff" ligature.

    Plain mode reads those words correctly, so a pair of tokens is joined when
    together they make a word plain mode found and apart they do not.
    """
    vocabulary = {_word_key(t) for t in plain.split()}
    vocabulary.discard("")

    def fix(paragraph: str) -> str:
        tokens = paragraph.split(" ")
        out: list[str] = []
        for token in tokens:
            if out:
                left, right = _word_key(out[-1]), _word_key(token)
                if (
                    left
                    and right
                    and left + right in vocabulary
                    and (left not in vocabulary or right not in vocabulary)
                ):
                    out[-1] += token
                    continue
            out.append(token)
        return " ".join(out)

    return "\n\n".join(fix(p) for p in text.split("\n\n"))


def tidy_pdf_lines(raw: str) -> str:
    """Join wrapped lines into paragraphs; paragraphs are separated by a blank line.

    A new paragraph starts after a blank line, at an indented line (a first-line
    indent or a heading), and at a list item. Words hyphenated across a line
    break are joined, and runs of spaces become one space.
    """
    lines = [(len(line) - len(line.lstrip()), re.sub(r"\s+", " ", line).strip()) for line in raw.splitlines()]
    longest = max((len(text) for _, text in lines), default=0)
    paragraphs: list[list[str]] = []
    current: list[str] = []
    previous_indent = 0
    for indent, text in lines:
        if not text:
            if current:
                paragraphs.append(current)
                current = []
            continue
        if current:
            last = current[-1]
            # An indented line starts a paragraph when the line before it
            # finished one: it ends a sentence or stops well short of the margin
            # (a heading). Otherwise it is wrapped text, such as in a table cell.
            indented = indent - previous_indent >= 4 and (
                _SENTENCE_END.search(last) or len(last) < 0.6 * longest
            )
            # A line that stops well short of the margin ends its paragraph,
            # unless it ends mid-word.
            short = len(last) < 0.6 * longest and not last.endswith("-")
            # Table-of-contents lines end in dot leaders and a page number.
            contents_line = re.search(r"\.{4,} ?\d+$", last)
            if indented or short or _LIST_ITEM.match(text) or contents_line:
                paragraphs.append(current)
                current = []
        current.append(text)
        previous_indent = indent
    if current:
        paragraphs.append(current)

    out = []
    for paragraph in paragraphs:
        joined = paragraph[0]
        for text in paragraph[1:]:
            if re.search(r"[A-Za-z]-$", joined) and text[:1].islower():
                joined = joined[:-1] + text  # "infor-" + "mation"
            else:
                joined = f"{joined} {text}"
        if not joined.isdigit():  # a page number on its own
            out.append(joined)
    return "\n\n".join(out)


def _join_pages(pages: list[str]) -> str:
    """Join pages, continuing a paragraph that runs onto the next page."""
    if not pages:
        return ""
    text = pages[0]
    for page in pages[1:]:
        if not _SENTENCE_END.search(text) and page[:1].islower():
            text = f"{text} {page}"
        else:
            text = f"{text}\n\n{page}"
    return text


def split_sentences(text: str) -> list[Sentence]:
    """Split text into sentences, keeping character offsets into `text`.

    Guarantee: for every sentence, text[start_char:end_char] == sentence.text.
    """
    segmenter = pysbd.Segmenter(language="en", clean=False, char_span=True)
    sentences: list[Sentence] = []
    for span in segmenter.segment(text):
        stripped = span.sent.strip()
        if not stripped:
            continue
        # Trim whitespace but keep offsets pointing at the real characters.
        start = span.start + (len(span.sent) - len(span.sent.lstrip()))
        sentences.append(
            Sentence(
                index=len(sentences),
                text=stripped,
                start_char=start,
                end_char=start + len(stripped),
            )
        )
    return sentences


def parse_document(filename: str, data: bytes) -> tuple[str, list[Sentence]]:
    """Load a document and return (full_text, sentences)."""
    text = extract_text(filename, data)
    if not text.strip():
        raise EmptyDocumentError(f"No readable text found in '{filename}'.")
    return text, split_sentences(text)
