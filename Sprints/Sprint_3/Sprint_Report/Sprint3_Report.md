# Sprint 3 Report (November 9 to December 7, 2026)

## What's New (User Facing)
- **Local SQLite Persistence & Project Management:** Researchers can create a **New Project**, **Open Project**, and save projects locally in an SQLite database so documents, codes, annotations, notes, and reports persist across restarts.
- **Document Workspace & Undo/Redo:** Full document upload (`.txt`, `.md`, `.pdf`, `.docx`), document reader view, and undo/redo history for editing and coding actions.
- **Working Hierarchical Codebook & Code Refactoring:** Researchers can create, rename, recolor, nest, delete, and refactor (merge/split) codes, with live counts of coded passages and pending suggestions.
- **Manual Coding & Direct Text Highlighting:** Researchers can assign codes either by selecting and highlighting text directly in the document reader or from semantic search results, with accepted passages highlighted in their assigned code's color.
- **Autocoding from the Codebook (Deductive):** QDAT matches stored sentences against existing codes and stages top matches as pending suggestions. Researchers review and accept or reject suggestions individually or in bulk, and rejected passages are not re-suggested.
- **Theme Discovery (Inductive):** QDAT clusters sentences with similar meaning into candidate themes labeled with keywords and example passages. Accepting a theme creates an AI-generated code with its sentences staged as suggestions.
- **Matrix, Notes & Reports:** Added a code-by-document matrix, a Notes workspace for research memos, and a project report with CSV export and printing.
- **Document Summaries:** The document reader shows a short summary made of the document's own key sentences, picked by meaning.
- **Jump to Location & Search Controls:** Clicking any search result, code reference, or suggestion opens the source document at that exact passage; minimum similarity, maximum similarity, and maximum result sliders tune the results, and individual results can be removed from a search.
- **Quick-Start Scripts & Windows Installer Package:** Added one-command startup scripts (`start.sh` / `start.bat`) and build scripts for a standalone Windows desktop installer using PyInstaller and Inno Setup (`packaging/`).

## Work Summary (Developer Facing)
Following the clients' November 3 demo feedback, we prioritized end-to-end coding workflows, local persistence, and human-in-the-loop autocoding. On the backend, we built a unified codebook and annotation store and API (`app/coding/`) where manual codes, AI suggestions, and accepted suggestions share one data model differentiated by status. To support saving projects locally within our sprint timeline, we implemented an SQLite persistence layer (`app/db.py`, `app/projects.py`) alongside undo/redo command history (`app/history.py`), notes (`app/notes.py`), and reporting (`app/reports.py`), replacing the PostgreSQL design we had originally planned, which we may revisit if needed. Deductive autocoding builds prototype vectors from code definitions and accepted examples, while inductive theme discovery clusters stored sentence vectors (`all-MiniLM-L6-v2`) and labels clusters via TF-IDF keywords. On the frontend, we connected the live Codebook (including code refactoring), Document Reader with direct text-selection coding, Search controls, Autocode review tabs, Project dialogs, and Explore pages (Matrix, Notes, Reports), and added the Windows installer build scripts (`packaging/`). We expanded our automated backend suite to **102 passing `pytest` tests** across 11 test modules, using a deterministic fake embedding model so the suite runs in a few seconds; thorough end-to-end UI and installer QA for the late-sprint additions remains minimal and will be expanded next semester.

Our biggest process challenges were late integration across feature branches and keeping documentation aligned with late-sprint additions. Key lessons from the semester include locking down shared data schemas early, merging branches weekly, and synchronizing documentation and Kanban issues as features land. Portions of boilerplate and test code were written with AI coding assistants; all code was reviewed and verified by the team, and the team remains responsible for everything submitted.

## Unfinished Work
While core local persistence, project management, manual/highlight coding, autocoding, summaries, and Explore views are now in place, several items move to CptS 423:
- **Comprehensive QA & Bug Testing of Late-Sprint Features:** Automated backend unit tests pass (102/102), but manual end-to-end UI and installer bug testing for SQLite project switching, undo/redo edge cases, text-selection coding, and the Windows installer was minimal due to time constraints and will be thoroughly tested in CptS 423.
- **PostgreSQL + `pgvector` Evaluation (Optional Scaling):** Evaluating whether to keep SQLite as the primary local backend or add optional PostgreSQL + `pgvector` support for larger multi-user or heavy vector workloads.
- **Document Preprocessing:** PDF line wrapping and standalone page numbers are now cleaned up, but repeated PDF headers and footers are not yet removed.
- **Embedding Model Benchmarking:** Comparing additional local embedding models against `all-MiniLM-L6-v2` on DGSS datasets.
- **CI/CD & Automated Builds:** Setting up automated GitHub Actions build pipelines for the PyInstaller + Inno Setup installer package.

## Completed Issues/User Stories
Here are links to the issues completed in this sprint:
- https://github.com/BitnaW/QDAT/issues/19 Connect the frontend to the backend
- https://github.com/BitnaW/QDAT/issues/21 Local database persistence (implemented via SQLite for project, document, code, and annotation storage)
- https://github.com/BitnaW/QDAT/issues/22 Autocoding 1 of 7, backend codebook and annotation store with a CRUD API
- https://github.com/BitnaW/QDAT/issues/23 Autocoding 2 of 7, backend suggestions from the codebook (deductive autocoding)
- https://github.com/BitnaW/QDAT/issues/24 Autocoding 3 of 7, backend theme discovery by clustering sentences (inductive autocoding)
- https://github.com/BitnaW/QDAT/issues/25 Autocoding 4 of 7, frontend codebook with list, create, edit, and delete
- https://github.com/BitnaW/QDAT/issues/26 Autocoding 5 of 7, frontend codes in the document reader and jump to a passage
- https://github.com/BitnaW/QDAT/issues/27 Autocoding 6 of 7, frontend Autocode page, Suggest from codebook
- https://github.com/BitnaW/QDAT/issues/28 Autocoding 7 of 7, frontend Autocode page, Discover themes
- https://github.com/BitnaW/QDAT/issues/40 Coding by selecting/highlighting text in the document reader
- https://github.com/BitnaW/QDAT/issues/41 Document summaries (key sentences shown in the document reader)

## Incomplete Issues/User Stories
Here are links to issues deferred to CptS 423:
- https://github.com/BitnaW/QDAT/issues/42 Cleaning headers and irrelevant text out of parsed documents is only partly done; repeated headers and footers remain.
- https://github.com/BitnaW/QDAT/issues/43 Comparing other embedding models against `all-MiniLM-L6-v2` was deferred.
- https://github.com/BitnaW/QDAT/issues/44 Automated CI/CD build pipelines and comprehensive QA/bug testing for the installer and persistence layer were deferred.

## Team Contributions
- **Evan Bay:** Built the core coding and autocoding architecture across issues #22–#28, including the codebook and annotation store/API, deductive and inductive autocoding algorithms, and the frontend Codebook, Document Reader, and Autocode pages.
- **Bitna White:** Implemented SQLite local persistence (`app/db.py`, `app/projects.py`), New/Open Project dialogs, undo/redo history, direct text-highlight coding, code refactoring, Explore views (Matrix, Notes, Reports), startup scripts (`start.sh`/`start.bat`), and the Windows installer (`packaging/`), and manages the GitHub repository and Kanban board.
- **Srishanth Reddy Surakanti:** Authored the Sprint 3 documentation across the repository, including the root/backend/frontend READMEs, system architecture and design specifications, test strategy, CptS 421 final report sections, and Sprint 3 report.

## Code Files for Review
Please review the following code files, which were actively developed during this sprint, for quality:
- [code/backend/app/db.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/db.py)
- [code/backend/app/projects.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/projects.py)
- [code/backend/app/coding/store.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/coding/store.py)
- [code/backend/app/coding/api.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/coding/api.py)
- [code/backend/app/autocoding/deductive.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/autocoding/deductive.py)
- [code/backend/app/autocoding/inductive.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/autocoding/inductive.py)
- [code/frontend/src/documents/DocumentReader.jsx](https://github.com/BitnaW/QDAT/blob/main/code/frontend/src/documents/DocumentReader.jsx)
- [code/frontend/src/autocode/ThemesTab.jsx](https://github.com/BitnaW/QDAT/blob/main/code/frontend/src/autocode/ThemesTab.jsx)

## Retrospective Summary
**What went well:**
- Client feedback from the November 3 demo gave the team a clear prioritization order.
- Building the unified coding/annotation layer first allowed manual coding, text-highlight coding, and autocoding to share one data model.
- Delivering SQLite local persistence, project management, and installer build scripts moved QDAT toward a standalone local research tool.
- 102 fast automated backend tests helped check the merged features.

**What we'd like to improve:**
- Merge feature branches weekly instead of integrating major features at the end of the sprint.
- Allocate dedicated buffer time at the end of the sprint for thorough end-to-end UI and installer bug testing.
- Keep GitHub issues, Kanban status, and documentation synchronized continuously as features are completed.

**Changes planned for next semester in CptS 423:**
- Perform thorough end-to-end QA and bug testing on SQLite persistence, undo/redo, text-highlight coding, and the Windows installer (and evaluate PostgreSQL + `pgvector` if needed).
- Remove repeated PDF headers and footers during parsing.
- Benchmark alternative local embedding models against `all-MiniLM-L6-v2` and automate installer builds.