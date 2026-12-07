# System Architecture

## Overview

QDAT is a local application with three parts. A React frontend sends requests to a FastAPI backend, and the backend uses a document parser, a local embedding model, and two in memory stores. Nothing leaves the researcher's computer, which is the main privacy requirement from our clients at DGSS.

## Diagram

```mermaid
flowchart LR
  UI["React frontend"] -->|"HTTP and JSON"| API["FastAPI backend"]
  API --> DOC["Document and search endpoints"]
  API --> COD["Coding endpoints"]
  API --> AUTO["Autocoding endpoints"]
  DOC --> PARSER["Parser (sentences and positions)"]
  DOC --> EMB["Embedding service (all-MiniLM-L6-v2)"]
  DOC --> SS[("Sentence store (in memory)")]
  COD --> CS[("Coding store (in memory)")]
  AUTO --> SS
  AUTO --> CS
  AUTO --> EMB
```

## Components

| Component | Responsibility | Technology |
|---|---|---|
| Frontend | Files, Search, Codebook, and Autocode pages | React, React Router, Vite, Tailwind CSS |
| Document endpoints | Upload, list, read, and search documents | FastAPI |
| Parser | Reads .txt, .md, .pdf, .docx and splits text into sentences with start and end positions | pysbd, pypdf, python-docx |
| Embedding service | Turns sentences and queries into vectors through a swappable model interface | sentence-transformers, all-MiniLM-L6-v2 |
| Sentence store | Holds documents, sentences, and one vector per sentence, and finds the closest sentences to a query | Python, NumPy |
| Coding store and API | Holds the codebook and annotations (coded passages) | Python, FastAPI |
| Autocoding | Deductive suggestions for existing codes and inductive theme discovery | NumPy, scikit-learn |

## Data flow

Uploading a document

1. The frontend sends the file to the backend.
2. The parser extracts the text and splits it into sentences, each with a start and end character position.
3. The embedding service creates one vector per sentence.
4. The sentence store keeps the text, sentences, and vectors.

Searching

1. The frontend sends the query and a minimum similarity.
2. The embedding service creates a vector for the query.
3. The sentence store compares it with every stored vector by cosine similarity and returns the best matches with their positions.

Manual coding

1. The researcher picks a code for a passage found by search.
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
* **Limitation.** Data lives in memory and is lost when the backend stops.

## Planned changes

A PostgreSQL database with the pgvector extension will replace the in memory stores, so projects are saved and similarity search can use a database index. The field names in the code already follow the planned tables. See the data model document.
