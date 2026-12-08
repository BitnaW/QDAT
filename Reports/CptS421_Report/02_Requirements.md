# 2. System Requirements

## 2.1 Functional Requirements

### Document Ingestion & Parsing
* **FR-1 (Multi-Format Upload):** The system shall allow researchers to upload `.txt`, `.md`, `.pdf`, and `.docx` documents through the web interface.
* **FR-2 (Sentence Segmentation & Character Offsets):** The backend shall split extracted document text into sentences (`pysbd`) and record exact `start_char` and `end_char` indices such that `text[start_char:end_char]` reproduces the exact sentence text.
* **FR-3 (Document Reader & Highlighting):** The frontend shall render full verbatim document text and highlight accepted coded passages in the assigned code's color.

### Local Embeddings & Semantic Search
* **FR-4 (Local Embedding Generation):** The system shall generate vector embeddings locally at upload time using `all-MiniLM-L6-v2` (with a swappable model registry via `QDAT_EMBEDDING_MODEL`) without transmitting document text over the network.
* **FR-5 (Semantic Search & Controls):** Researchers shall be able to query documents by natural-language meaning and filter results using minimum similarity threshold and maximum results sliders.
* **FR-6 (Jump-to-Source Traceability):** Clicking any search result, code reference, or autocoding suggestion shall open the source document and scroll/highlight the exact passage.

### Codebook & Manual Coding
* **FR-7 (Hierarchical Codebook CRUD):** Researchers shall be able to create, rename, recolor, nest (parent/child hierarchy), and delete codes, viewing counts of accepted passages and pending suggestions per code.
* **FR-8 (Manual Coding):** Researchers shall be able to assign any codebook code to a passage returned by semantic search or to text highlighted in the document reader.

### Human-in-the-Loop Autocoding
* **FR-9 (Deductive Autocoding):** Given selected codes and documents, the system shall rank candidate sentences against a prototype vector built from each code's definition and accepted examples, storing matches as pending suggestions.
* **FR-10 (Inductive Theme Discovery):** The system shall cluster stored sentence vectors and extract TF-IDF keywords to propose candidate themes with representative example sentences.
* **FR-11 (Explicit Researcher Review):** No AI suggestion or discovered theme shall be applied automatically; researchers must accept or reject suggestions individually or in bulk, and rejected passages shall not be re-suggested for the same code.

### Projects, Editing & Analysis
* **FR-12 (Projects):** Researchers shall be able to create, open, and rename projects whose data is kept separate.
* **FR-13 (Undo & Redo):** Researchers shall be able to undo and redo changes to saved data during a session.
* **FR-14 (Code Refactoring):** Researchers shall be able to merge codes and split a code's passages into a new code.
* **FR-15 (Matrix, Notes & Reports):** The system shall provide a code-by-document matrix, research notes, a project report, and CSV exports.
* **FR-16 (Document Summaries):** The system shall show a summary made of a document's own most representative sentences.

## 2.2 Non-Functional Requirements
* **NFR-1 (Data Privacy & Offline Execution):** After initial model download, all parsing, embedding, search, and clustering operations shall execute locally on the host machine with zero outbound data transmission.
* **NFR-2 (Usability):** The UI layout shall follow familiar NVivo conventions (navigation sidebar, document list/reader, codebook tree, inspector pane) to minimize training overhead for DGSS researchers.
* **NFR-3 (Testability & Maintainability):** The backend shall decouple embedding inference behind an abstract model interface so automated `pytest` suites execute in a few seconds using a deterministic fake model.
* **NFR-4 (Local Persistence):** Documents, sentence embeddings, codes, annotations, and notes shall be saved in local SQLite files, one per project, and survive application restarts.