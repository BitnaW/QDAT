# System Architecture

## Overview

QDAT is a local application with three parts. A React frontend sends requests to a FastAPI backend, and the backend uses a document parser, a local embedding model, and a local SQLite database. Nothing leaves the researcher's computer, which is the main privacy requirement from our clients at DGSS.

## Diagram

```mermaid
flowchart LR
  UI["React frontend"] -->|"HTTP and JSON"| API["FastAPI backend"]
  API --> DOC["Document and search endpoints"]
  API --> COD["Coding endpoints"]
  API --> AUTO["Autocoding endpoints"]
  DOC --> PARSER["Parser (sentences and positions)"]
  DOC --> EMB["Embedding service (all-MiniLM-L6-v2)"]
  DOC --> SS["Sentence store"]
  COD --> CS["Coding store"]
  API --> EXT["Project, undo, note, and report endpoints"]
  SS --> DB[("SQLite file per project")]
  CS --> DB
  EXT --> DB
  EXT --> SS
  EXT --> CS
  AUTO --> SS
  AUTO --> CS
  AUTO --> EMB
```

## Components

| Component | Responsibility | Technology |
|---|---|---|
| Frontend | Documents, Codes, Autocode, Queries, Notes, Visualizations, and Reports pages, plus project dialogs | React, React Router, Vite, Tailwind CSS |
| Document endpoints | Upload, list, read, delete, summarize, and search documents | FastAPI |
| Parser | Reads .txt, .md, .pdf, .docx and splits text into sentences with start and end positions | pysbd, pypdf, python-docx |
| Embedding service | Turns sentences and queries into vectors through a swappable model interface | sentence-transformers, all-MiniLM-L6-v2 |
| Sentence store | Holds documents, sentences, and one vector per sentence, and finds the closest sentences to a query | Python, NumPy |
| Coding store and API | Holds the codebook and annotations (coded passages) | Python, FastAPI |
| Autocoding | Deductive suggestions for existing codes and inductive theme discovery | NumPy, scikit-learn |
| Database (`app/db.py`) | Saves documents, vectors, codes, annotations, and notes | SQLite |
| Projects (`app/projects.py`) | One database file per project and a JSON list of projects | Python |
| History (`app/history.py`) | Undo and redo of saved changes | SQLite triggers |
| Notes and reports (`app/notes.py`, `app/reports.py`) | Memos, code-by-document matrix, report, CSV exports | FastAPI |
| Packaging (`packaging/`) | Build scripts for a Windows app and installer | PyInstaller, Inno Setup |

## Data flow

Uploading a document

1. The frontend sends the file to the backend.
2. The parser extracts the text and splits it into sentences, each with a start and end character position.
3. The embedding service creates one vector per sentence.
4. The sentence store saves the text, sentences, and vectors to SQLite and keeps a copy in memory for fast search.

Searching

1. The frontend sends the query and a similarity range.
2. The embedding service creates a vector for the query.
3. The sentence store compares it with every stored vector by cosine similarity and returns the best matches with their positions.

Manual coding

1. The researcher picks a code for a passage found by search or highlighted in the document reader.
2. The backend checks the document and offsets, then saves an accepted annotation that stores the exact text from the document.

Deductive autocoding

1. For each chosen code, the backend builds a prototype vector from the code's definition and any accepted examples.
2. It ranks stored sentence vectors against each prototype. Sentences are not embedded again.
3. The best matches are saved as unverified suggestions. Accepted, manual, and rejected passages are not suggested again.

Theme discovery

1. The backend clusters the stored sentence vectors with average linkage agglomerative clustering.
2. Each cluster is described by TF-IDF keywords and the sentences nearest its center.
3. Nothing is saved until the researcher accepts a theme, which creates an AI generated code and its suggestions.

## Why these technologies

* **Python** has strong document, machine learning, and clustering libraries, and the whole team knows it.
* **FastAPI** is lightweight, validates requests automatically, and generates API documentation for the frontend team.
* **React** is component based, so the interface can be built in independent pieces.
* **all-MiniLM-L6-v2** is small enough to run on an ordinary laptop, so embeddings are created on the device and no data is sent out.
* **A swappable model interface** means a different embedding model can be tried by adding one adapter, without changing the rest of the code.

## Non functional notes

* **Privacy.** All processing is local. The only network use is the one time model download.
* **Researcher control.** AI output is always stored as a suggestion until a person accepts it.
* **Repeatability.** Theme discovery uses no random steps, so the same data gives the same themes.
* **Performance.** Search compares a query with every stored vector, which is fine for current document sizes. Theme discovery refuses to run on more than 5,000 sentences at once.
* **Limitation.** The database files are not encrypted, and undo history is cleared when the backend restarts.

## Planned changes

SQLite was chosen over the originally planned PostgreSQL with pgvector because of time constraints. The team may keep it, or add PostgreSQL later if larger or multi-user projects need it.
