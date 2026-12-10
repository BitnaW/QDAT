# Qualitative Data Analysis Tool (QDAT)

## Project summary

### One sentence description of the project

QDAT is a local, privacy focused tool that helps researchers organize, search, and code qualitative documents by meaning, without sending their data to any outside service.

### Additional information about the project

QDAT is being built for the Washington State University Division of Governmental Studies and Services (DGSS).

Researchers often have to read through large piles of survey responses, interview transcripts, and discussion notes to find recurring ideas and themes. Doing that by hand takes a long time, and general purpose AI tools can put sensitive data at risk or make it hard to see where an answer came from. QDAT runs entirely on the researcher's own computer. It breaks documents into sentences, turns each sentence into an embedding that represents its meaning, and lets the researcher search for related passages even when the exact words differ. Researchers can code passages by hand or by highlighting text in the reader, ask QDAT to suggest passages for their codes, or let it discover themes. Every result links back to its original document and text location.

Project goals

* **Secure data processing.** Keep research data local and never send document contents to external services.
* **Automated coding.** Group related passages and suggest codes using machine learning.
* **Document management.** Upload and organize multiple documents in saved projects.
* **Semantic search.** Find passages by meaning instead of exact keywords.
* **Source traceability.** Link codes and search results back to the original text.
* **Code management.** Review, rename, merge, split, and organize codes.
* **Research summaries.** Show recurring themes, matrices, notes, and reports across documents.
* **Usability.** An interface modeled on NVivo so researchers can pick it up quickly.

Current status (end of Sprint 3)

* Local SQLite persistence with multi-project management (`New Project`, `Open Project`, and automatic local saving across restarts)
* Document upload and parsing for `.txt`, `.md`, `.pdf`, and `.docx` files, with the start and end position of every sentence
* Local embeddings with the `all-MiniLM-L6-v2` model and semantic search with similarity controls
* A hierarchical codebook with nested, colored codes, undo/redo history, and code refactoring (merge and split)
* Manual coding from search results and by selecting/highlighting text directly in the document reader, with accepted passages highlighted in the code's color
* Autocoding suggestions for existing codes (deductive), and theme discovery (inductive) that groups similar sentences
* Explore views for code-by-document matrices, researcher notes, and summary reports with CSV export
* Document summaries with code counts, passages and coverage for each document
* Jump to the exact location of any result in its source document
* One-command startup scripts (`start.sh` and `start.bat`), Windows installer build scripts (`packaging/`), and 102 automated backend tests

Planned features deferred to CptS 423 include removing repeated headers and footers from parsed PDFs, comparing alternative embedding models, automated CI/CD installer builds, and comprehensive end-to-end QA/bug testing on the late-sprint persistence and UI additions.

## Installation

### Prerequisites

* Git
* Python 3.10 to 3.13 (3.12 is recommended; Python 3.14+ cannot install the pinned packages without a C compiler)
* Node.js 18 or newer, which includes `npm`
* An internet connection for the first setup, to download the Python packages and the embedding model
* A few gigabytes of free disk space, because the machine learning libraries and model are large

SQLite is included with Python, so no separate database installation is required.

### Add-ons

* **FastAPI and Uvicorn** run the backend API.
* **SQLite (`sqlite3`)** persists projects, documents, sentences, codes, annotations, notes, and reports locally.
* **sentence-transformers** runs the `all-MiniLM-L6-v2` embedding model on the researcher's own machine.
* **pysbd** splits text into sentences, **pypdf** reads PDF files, and **python-docx** reads Word files.
* **NumPy and scikit-learn** compare embeddings and cluster sentences into themes.
* **React, React Router, Vite, and Tailwind CSS** make up the frontend.
* **PyInstaller and Inno Setup** package QDAT into a standalone Windows desktop installer (`packaging/`).
* **pytest and httpx** run the backend tests.

### Quick Start (Recommended)

Clone the repository and run the startup script from the repository root:

```bash
git clone https://github.com/BitnaW/QDAT.git
cd QDAT
```

* **macOS or Linux:**
  ```bash
  ./start.sh
  ```
* **Windows:** Double-click `start.bat` or run `start.bat` in Command Prompt.

The script creates a Python virtual environment, installs any missing backend and frontend packages, starts both servers, and opens http://localhost:5173 in your browser. The first run downloads the Python libraries and embedding model and takes a few minutes; later starts are fast and work offline.

### Manual Installation Steps

If you prefer to start the backend and frontend separately:

1. **Backend (macOS / Linux):**
   ```bash
   cd code/backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python -m uvicorn app.main:app --reload
   ```
   *(On Windows PowerShell, use `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1`.)*

2. **Frontend (in a second terminal from the repository root):**
   ```bash
   cd code/frontend
   npm install
   npm run dev
   ```
   *(On Windows PowerShell, use `npm.cmd install` and `npm.cmd run dev` if scripts are blocked.)*

Open the address Vite prints (usually http://localhost:5173). The backend API runs at http://127.0.0.1:8000 (`http://127.0.0.1:8000/api/health` returns `{"status": "ok"}` and `http://127.0.0.1:8000/docs` shows the interactive API documentation).

### Standalone Windows Installer

To build a standalone Windows installer (`QDAT-Setup-0.1.0.exe`) or portable zip (`QDAT-windows.zip`) that bundles Python, the frontend, and the `all-MiniLM-L6-v2` model so clients need no setup or internet connection, see [packaging/README.md](packaging/README.md).

### Running Backend Tests

With the backend virtual environment active, install the test dependencies and run `pytest`. The test suite uses a small fake embedding model and temporary SQLite databases, so all 102 tests run in a few seconds with no network access:

```bash
cd code/backend
pip install -r requirements-dev.txt
pytest
```

## Functionality

1. **Projects.** Create a new project or switch between existing saved projects (`New Project` / `Open Project`). All documents, codes, annotations, notes, and reports are saved automatically in SQLite.
2. **Files & Document Reader.** Import one or more `.txt`, `.md`, `.pdf`, or `.docx` files. Each file shows how many codes and passages it has, and clicking it opens a document summary (codes, passages, coverage and suggestions, with the most used codes) and the full text with color-coded highlights. Changes can be undone and redone.
3. **Search.** Type a word or phrase. QDAT returns sentences with similar meaning, ranked by similarity. The minimum and maximum similarity sliders set the range of matches, the maximum results slider limits how many are shown, and individual results can be removed. Clicking a result opens the document at that passage.
4. **Codebook & Refactoring.** Create codes with a name, description, color, and optional parent. Rename, recolor, merge, or split codes, and select any code to see every passage coded with it and jump directly to it.
5. **Manual & Highlight Coding.** Assign codes either from semantic search results or by selecting and highlighting text directly in the document reader. Accepted passages are highlighted in the code's color.
6. **Autocode, Suggest from codebook.** Choose codes and documents and run deductive autocoding. QDAT finds the sentences that best match each code and lists them as suggestions to accept or reject individually or in bulk.
7. **Autocode, Discover themes.** QDAT groups similar sentences into candidate themes with TF-IDF keywords and example sentences. Accepting a theme creates a new AI-generated code and stages its sentences as suggestions.
8. **Explore (Matrix, Notes & Reports).** View code counts across documents in a Matrix, record research memos in Notes, and review project summaries in Reports.

## Known Problems

* **Minimal QA on late-sprint features:** Automated backend unit tests pass (102/102), but end-to-end UI and installer bug testing for SQLite project switching, undo/redo edge cases, direct text-highlight coding, and the Windows installer is still minimal and will be expanded in CptS 423.
* **Header/footer noise:** Repeated page headers, footers, and other boilerplate in PDFs can still appear as sentences and search results.
* **Single embedding model:** Only `all-MiniLM-L6-v2` is currently wired in; alternative embedding models have not been benchmarked yet.
* **Deferred features:** Automated CI/CD installer builds are not implemented yet.
* **CORS ports:** If Vite starts on a port other than `5173` or `3000`, the backend will block its requests unless the port is added to CORS origins.

## Additional Documentation

* Sprint reports
  * [Sprint 1 report](Sprints/Sprint_1/Sprint_Report/Sprint1_Report.md)
  * [Sprint 2 report](Sprints/Sprint_2/Sprint_Report/Sprint2_Report.md)
  * [Sprint 3 report](Sprints/Sprint_3/Sprint_Report/Sprint3_Report.md)
* Meeting minutes
  * [Sprint 1 minutes](Sprints/Sprint_1/MoM/)
  * [Sprint 2 minutes](Sprints/Sprint_2/MoM/)
* [Backend notes](code/backend/README.md) and [API documentation](code/backend/API_Documentation.md)
* [Frontend notes](code/frontend/README.md)
* [Windows packaging guide](packaging/README.md)
* [System architecture](Reports/CptS421_Report/03_System_Architecture.md) and [data model](Reports/CptS421_Report/04_Design_Specification.md)
* [Progress report](Reports/CptS421_Report/06_Progress_Report.md)
* [Test strategy](testing/test_strategy.md)

## License

This project uses the MIT license. See the `LICENSE` file.