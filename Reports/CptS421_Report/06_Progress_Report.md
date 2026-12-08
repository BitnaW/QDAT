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
* **Hierarchical Codebook & Annotation Store:** Implemented full CRUD APIs and UI for creating, renaming, recoloring, nesting, and deleting codes, unified under a single annotation data model for manual, suggested, and accepted passages, with rejected suggestions remembered.
* **Manual Coding & Reader Highlights:** Added passage coding from search results and by highlighting text in the reader, with color-coded verbatim passage highlighting in the document reader.
* **Deductive & Inductive Autocoding:** Built prototype-vector matching against existing codebook definitions and TF-IDF-labeled vector clustering for theme discovery, complete with single and bulk accept/reject workflows.
* **Search Controls & Jump-to-Location:** Added minimum similarity, maximum similarity, and maximum result sliders plus one-click jump-to-passage navigation from search results, code references, and suggestions.
* **Persistence & Projects:** Added SQLite storage with multiple projects (New and Open Project) and undo/redo.
* **Code Refactoring & Analysis:** Added code merging and splitting, a code-by-document matrix, notes, reports with CSV export, and key-sentence document summaries.
* **Setup & Packaging:** Added `start.sh` / `start.bat` and Windows installer build scripts.
* **Automated Verification:** Grew the backend suite to 102 `pytest` tests using a lightweight fake embedding model, running in a few seconds.

## 6.2 Current Status & Known Limitations
* The core workflows (projects, upload, search, manual and highlight coding, autocoding, reports, and jump-to-source) are implemented in the React + FastAPI application and saved locally in SQLite.
* Manual end-to-end UI and installer testing of the late-sprint features has been minimal. Repeated PDF headers and footers are not removed, only one embedding model is available, and installer builds are not automated.

## 6.3 Roadmap for CptS 423 (Next Semester)
1. **Testing & Bug Fixing:** Test project switching, undo/redo, highlight coding, and the Windows installer end to end.
2. **Document Preprocessing:** Remove repeated headers and footers during parsing.
3. **Model Evaluation:** Benchmark other local embedding models against `all-MiniLM-L6-v2` on DGSS sample transcripts.
4. **Release & Scaling:** Automate installer builds and decide whether PostgreSQL + `pgvector` is needed beyond SQLite.
