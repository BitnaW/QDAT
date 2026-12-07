# Design Specification

## Data model

QDAT keeps four kinds of records. Today they live in memory in two stores, the sentence store and the coding store. The field names below are the ones in the code and are the ones planned for the PostgreSQL tables.

## Current records

**Document** has an id, a filename, and the full extracted text.

**Sentence** belongs to a document and has an index, the sentence text, a start position (inclusive), and an end position (exclusive) in the document text. Each sentence has one embedding vector. The all-MiniLM-L6-v2 model produces vectors with 384 numbers.

**Code** has an id, a name, an optional description, a color, an optional parent code, a flag for whether it was AI generated, and a creation time. A code's name must be unique among its siblings, ignoring case, and a code cannot become its own parent or descendant. Deleting a code deletes its child codes and their annotations.

**Annotation** is a coded passage. It has an id, a document id, a code id, a start and end position, the selected text, a confidence score from 0 to 1, a flag for whether an AI suggested it, a flag for whether a person verified it, optional notes, and a creation time. A manual annotation is verified immediately and has a confidence of 1. An AI suggestion starts unverified until it is accepted.

## Planned PostgreSQL schema

```mermaid
erDiagram
  DOCUMENTS ||--o{ SENTENCES : "is split into"
  DOCUMENTS ||--o{ ANNOTATIONS : "has coded passages"
  CODES ||--o{ ANNOTATIONS : "is applied by"
  CODES ||--o{ CODES : "is parent of"
  DOCUMENTS {
    uuid id
    text filename
    text content
  }
  SENTENCES {
    uuid id
    uuid document_id
    int sentence_index
    text content
    int start_char
    int end_char
    vector embedding
  }
  CODES {
    uuid id
    text name
    text description
    text color
    uuid parent_id
    bool is_ai_generated
    timestamp created_at
  }
  ANNOTATIONS {
    uuid id
    uuid document_id
    uuid code_id
    int start_char
    int end_char
    text selected_text
    float confidence_score
    bool is_ai_suggested
    bool is_verified
    text notes
    timestamp created_at
  }
```

This schema is planned and not built yet.

## Relationships and rules

* One document has many sentences and many annotations.
* One code has many annotations, and a code can have child codes.
* Positions always refer to the document text, so any annotation or search result can be traced to its exact place in the source.
* Rejecting an AI suggestion remembers the passage and code so the same suggestion is not made again. Deleting an annotation does not.
* Re-running autocoding replaces unreviewed suggestions only. Accepted and manual annotations are kept.

## Indexing plan

For the PostgreSQL version, an index on the sentence embedding column for cosine distance, indexes on the document id columns, and a unique index on code name within a parent. Today search is a plain comparison against every stored vector.

## Interface design

The interface is modeled on NVivo with a ribbon, a side navigation, a working area, and a status bar. Pages are Files, Search, Codebook, and Autocode. The client's feedback was that they care about function more than form, so features they would not use were left out.
