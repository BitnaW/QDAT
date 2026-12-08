# 6. CptS 421 Progress Report (Sprints 1–3)

## 6.1 Summary of Accomplishments by Sprint

### Sprint 1 (Foundation & Requirements)
* Conducted kickoff and discovery meetings with WSU DGSS sponsors (Season Hoard & Daniel Mueller) to define privacy constraints, file format needs, and NVivo-inspired UX expectations.
* Established repository structure, FastAPI backend skeleton, React + Vite + Tailwind frontend layout, and initial `all-MiniLM-L6-v2` embedding prototype.

### Sprint 2 (Document Parsing & Semantic Search)
* Implemented multi-format local parsing (`.txt`, `.md`, `.pdf`, `.docx`) with sentence boundary segmentation (`pysbd`) and exact `start_char` / `end_char` offset tracking.
* Built local vector indexing and cosine similarity semantic search over uploaded documents.
* Delivered the November 3 client demo and gathered stakeholder feedback prioritizing manual coding, codebook management, jump-to-passage navigation, and similarity threshold controls.

### Sprint 3 (Coding, Autocoding & Verification)
* **Hierarchical Codebook & Annotation Store:** Implemented full CRUD APIs and UI for creating, renaming, recoloring, nesting, and deleting codes, unified under a single annotation data model (`manual`, `suggested`, `accepted`, `rejected`).
* **Manual Coding & Reader Highlights:** Added passage coding directly from search results and color-coded verbatim passage highlighting in the document reader.
* **Deductive & Inductive Autocoding:** Built prototype-vector matching against existing codebook definitions and TF-IDF-labeled vector clustering for theme discovery, complete with single and bulk accept/reject workflows.
* **Search Controls & Jump-to-Location:** Added minimum similarity and maximum result sliders plus one-click jump-to-passage navigation from search results, code references, and suggestions.
* **Automated Verification:** Wrote 64 `pytest` tests using a lightweight fake embedding model, running the entire backend suite in ~1 second.

## 6.2 Current Status & Known Limitations
* All core end-to-end workflows (upload, parse, embed, semantic search, manual coding, deductive/inductive autocoding, and jump-to-source) are operational in the integrated React + FastAPI application.
* Storage currently runs in memory (resets on backend restart). Direct text-selection coding in the reader, PDF/DOCX header/footer cleanup, document summaries, multi-model embedding comparisons, and PostgreSQL + `pgvector` persistence are scoped and tracked as issues for CptS 423.

## 6.3 Roadmap for CptS 423 (Next Semester)
1. **PostgreSQL + `pgvector` Persistence:** Implement durable relational and vector storage using the schemas specified in `04_Design_Specification.md`, enabling multi-project support (`New Project`).
2. **Direct Reader Text Selection & Code Merging/Splitting:** Allow researchers to highlight arbitrary spans in the document reader to code directly and merge or split existing codes.
3. **Document Preprocessing & Summaries:** Filter recurring headers/footers during parsing and add extractive/local document summaries.
4. **Model Evaluation & Packaging:** Benchmark additional local embedding models against `all-MiniLM-L6-v2` on DGSS sample transcripts and package the application for streamlined local deployment.