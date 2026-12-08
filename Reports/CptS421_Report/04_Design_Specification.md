# Design Specification

## Data model

QDAT saves its data in SQLite, one database file per project (`app/db.py`). The sentence store and coding store also keep a copy in memory so reads and search are fast.

## Current records

**Document** has an id, a filename, and the full extracted text.

**Sentence** belongs to a document and has an index, the sentence text, a start position (inclusive), and an end position (exclusive) in the document text. Each sentence has one embedding vector. The all-MiniLM-L6-v2 model produces vectors with 384 numbers.

**Code** has an id, a name, an optional description, a color, an optional parent code, a flag for whether it was AI generated, and a creation time. A code's name must be unique among its siblings, ignoring case, and a code cannot become its own parent or descendant. Deleting a code deletes its child codes and their annotations.

**Annotation** is a coded passage. It has an id, a document id, a code id, a start and end position, the selected text, a confidence score from 0 to 1, a flag for whether an AI suggested it, a flag for whether a person verified it, optional notes, and a creation time. A manual annotation is verified immediately and has a confidence of 1. An AI suggestion starts unverified until it is accepted.

## SQLite schema

```mermaid
erDiagram
  documents ||--o{ sentences : "is split into"
  documents ||--o{ annotations : "has coded passages"
  codes ||--o{ annotations : "is applied by"
  codes ||--o{ codes : "is parent of"
  documents {
    int position PK
    text id UK
    text filename
    text text
  }
  sentences {
    text document_id PK
    int idx PK
    text text
    int start_char
    int end_char
    blob embedding
  }
  codes {
    int position PK
    text id UK
    text name
    text description
    text color
    text parent_id
    int is_ai_generated
    text created_at
  }
  annotations {
    int position PK
    text id UK
    text document_id
    text code_id
    int start_char
    int end_char
    text selected_text
    real confidence_score
    int is_ai_suggested
    int is_verified
    text notes
    text created_at
  }
  notes {
    int position PK
    text id UK
    text target_type
    text target_id
    text title
    text body
    text created_at
    text updated_at
  }
```

Three supporting tables are `rejected_spans` (suggestions a person rejected), `annotation_document_order` (grouping order for annotations), and `meta` (counters). The list of projects is kept outside the database in `projects.json`.

## Relationships and rules

* One document has many sentences and many annotations.
* One code has many annotations, and a code can have child codes.
* Positions always refer to the document text, so any annotation or search result can be traced to its exact place in the source.
* Rejecting an AI suggestion remembers the passage and code so the same suggestion is not made again. Deleting an annotation does not.
* Re-running autocoding replaces unreviewed suggestions only. Accepted and manual annotations are kept.

## Indexing

Annotations are indexed by code and by document, and notes by their target. Vectors are stored as binary values, and search compares the query with every vector in memory.

## Interface design

The interface is modeled on NVivo with a ribbon, a side navigation, a working area, and a status bar. Pages are Documents, Codes, Autocode, Queries, Notes, Visualizations, and Reports. The client's feedback was that they care about function more than form, so features they would not use were left out.
