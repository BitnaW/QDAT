# Qualitative Data Analysis Tool (QDAT)

## Project summary

### One sentence description of the project

QDAT is a local, privacy focused tool that helps researchers organize, search, and code qualitative documents by meaning, without sending their data to any outside service.

### Additional information about the project

QDAT is being built for the Washington State University Division of Governmental Studies and Services (DGSS).

Researchers often have to read through large piles of survey responses, interview transcripts, and discussion notes to find recurring ideas and themes. Doing that by hand takes a long time, and general purpose AI tools can put sensitive data at risk or make it hard to see where an answer came from. QDAT runs entirely on the researcher's own computer. It breaks documents into passages, turns each passage into an embedding that represents its meaning, and lets the researcher search for related passages even when the exact words differ. Every result links back to its original document and text location.

Project goals

* **Secure data processing.** Keep research data local and never send document contents to external services.
* **Automated coding.** Group related passages and suggest codes using machine learning.
* **Document management.** Upload and organize multiple documents in a project.
* **Semantic search.** Find passages by meaning instead of exact keywords.
* **Source traceability.** Link codes and search results back to the original text.
* **Code management.** Review, rename, merge, split, and organize codes.
* **Research summaries.** Show recurring themes across documents.
* **Usability.** An interface modeled on NVivo so researchers can pick it up quickly.

Current status (Sprint 3)

* Document upload for .txt, .md, .pdf, and .docx files (Import button, the + button, or drag and drop), with the start and end position of every text segment. Documents can be filtered by name and deleted.
* Local storage of documents, text segments, embeddings, codes, and annotations in a SQLite file, so work is kept between runs
* Semantic search with a similarity range (minimum and maximum), removing results, opening a result in its document, and adding results to a code
* Codebook with nested codes; merge, split, and reassign codes; and coding by hand by selecting text in a document
* Autocoding: suggestions from the codebook and theme discovery, which are only applied once accepted
* Extractive document summaries: the sentences that best represent each document
* Several projects: New project and Open project create, open, and rename projects, each with its own files, codes, and undo history
* Undo and redo for every action that changes data (toolbar buttons, Ctrl+Z, and Ctrl+Y or Ctrl+Shift+Z)
* NVivo style interface with Overview, Documents, Codes, Autocode, and Queries pages

Planned features that are not built yet include deleting projects, comparing embedding models, notes, sentiment, visualizations, and reports.

## Installation

### Prerequisites

Install these before starting.

* Git
* Python 3.10 to 3.13 (3.12 is recommended). Newer versions such as 3.14 cannot install the pinned packages without a C compiler
* Node.js 18 or newer, which includes npm

No database server is needed. QDAT uses SQLite, which is built into Python.

### Add-ons

* **FastAPI and Uvicorn** run the backend API.
* **React, React Router, Vite, and Tailwind CSS** make up the frontend.
* **SQLite** (built into Python) saves documents, text segments, embeddings, codes, and annotations in one local file, so nothing leaves the machine and work survives a restart.
* **The all-MiniLM-L6-v2 embedding model** turns text into embeddings on the researcher's own machine.
* **The document parsing libraries listed in requirements.txt** read .txt, .md, .pdf, and .docx files.
* **pytest** runs the backend tests.

### Installation Steps

Clone the Sprint 2 branch of the repository.

```bash
git clone -b BRANCH_NAME https://github.com/BitnaW/QDAT.git
cd QDAT
```

#### Quick start (one command)

From the QDAT folder, start everything with one command. The first run creates the Python virtual environment and installs the backend and frontend packages if they are missing. Later runs skip straight to starting. If the environment uses a Python version outside 3.10 to 3.13, `start.bat` stops and prints the two commands that recreate it with Python 3.12.

* **Windows:** double-click `start.bat`, or run `.\start.bat` in PowerShell or Command Prompt. It opens a "QDAT backend" window and a "QDAT frontend" window, then opens http://localhost:5173 in your browser. Close both windows to stop QDAT. Because it is a batch file, PowerShell's script execution policy does not block it.
* **macOS or Linux:** run `./start.sh`. Both servers run in that terminal and the browser opens when the frontend is ready. Press Ctrl+C to stop both.

The scripts use a `.venv` folder at the repository root, or `code/backend/.venv` if that is the one you already have. If you change `requirements.txt` or `package.json`, run the manual install commands below once (or delete `code/frontend/node_modules`) so the new packages are installed.

#### Manual setup

Set up and start the backend on macOS or Linux.

```bash
cd code/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1` instead of the `source` line.

The first time the embedding service runs, it downloads the all-MiniLM-L6-v2 model, so that first run needs an internet connection. After that, everything runs locally.

The backend saves everything in `code/backend/data/qdat.db`, which it creates on first start. To keep the data somewhere else, set `QDAT_DB_PATH` to a file path before starting the backend. To start over with an empty project, stop the backend and delete that file (and any `qdat.db-wal` and `qdat.db-shm` files next to it). Back up your work by copying the file while the backend is stopped.

Set up and start the frontend in a second terminal.

```bash
cd code/frontend
npm install
npm run dev
```

Open the address Vite prints, usually http://localhost:5173. The backend runs at http://127.0.0.1:8000, and http://127.0.0.1:8000/api/health should return a status of ok. Automatic API documentation is at http://127.0.0.1:8000/docs.

To run the backend tests, open a terminal in the backend folder with the virtual environment still activated. The tests use temporary databases and never touch your saved data.

```bash
cd code/backend
pytest
```

## Functionality

This walkthrough follows the Sprint 3 work.

1. **Overview.** The landing page of the open project, with counts of sources, codes, and references. Use New project or Open project (in the toolbar, or the project name under QDAT) to start another project or switch between them.
2. **Documents.** Upload .txt, .md, .pdf, or .docx files with Import, the + button, or by dropping them on the window. The backend splits each file into segments, records where each segment starts and ends in the original text, and stores the segments and their embeddings locally. Like NVivo and ATLAS.ti, the view shows the document list on the left, the open document in the middle with coded passages highlighted and coding stripes in the margin, and the codes on the right. Select text, then click a code on the right (or use + for a new code) to apply it. Each document opens with a short summary of its key sentences. Hover a document and click × to delete it.
3. **Codes.** Create, edit, nest, merge, split, and delete codes, and see every passage coded with each one. Tick passages to move them to another code. When a code with passages is deleted, QDAT asks whether to move the passages to another code or delete them.
4. **Autocode.** Suggest passages for existing codes, or discover themes and accept them as new codes. Suggestions can be accepted or rejected one at a time or in bulk.
5. **Queries.** Type a word or phrase. QDAT returns passages with similar meaning, ranked by a similarity score, even when they do not share the same words. Narrow the results with the minimum and maximum similarity, remove results you do not need, open a result in its document, or add results to a code.
6. **Notes.** Write memos about the project, a document or a code. Open Notes from the sidebar, or use the Notes button in a document's toolbar or a code's inspector to see and add notes about that item.
7. **Visualizations.** A code-by-document matrix shows how many accepted passages each code has in each document. Click a count to read those passages and open them in their document. Export the matrix as CSV.
8. **Reports.** A project summary with document, code and passage counts, every code with example quotes from different documents, a table of documents, and the project notes. Export a summary CSV or every coded passage as CSV, or print the page (or save it as PDF).
9. **Undo and redo.** Every change (uploading or deleting a file, creating, editing or deleting a code, coding, accepting or rejecting suggestions, running autocode, accepting a theme, adding, editing or deleting a note) can be undone with the toolbar arrows or Ctrl+Z, and redone with Ctrl+Y. The history starts fresh each time the backend starts.

## Known Problems

* Comparing embedding models, which the clients asked for on November 3, is not built yet. Only all-MiniLM-L6-v2 is available.
* Undo history is kept in memory, so it is cleared when the backend restarts (the data itself is saved).
* Summaries are extractive: they quote the document's most representative sentences rather than writing new text.
* Theme keywords can include speaker labels such as "participant".
* The first run needs an internet connection to download the embedding model.


## Additional Documentation

* Sprint reports
  * [Sprint 1 report](Sprints/Sprint_1/Sprint_Report/Sprint1_Report.md)
  * [Sprint 2 report](Sprints/Sprint_2/Sprint_Report/Sprint2_Report.md)
* Meeting minutes
  * [Sprint 1 minutes](Sprints/Sprint_1/MoM/)
  * [Sprint 2 minutes](Sprints/Sprint_2/MoM/)
* Sprint 2 demo video and slides
  * [Video link](Sprints/Sprint_2/Video/Sprint2_Demo.md)
  * [Slides](Sprints/Sprint_2/PPT/)
* [Backend notes](code/backend/README.md) and [API documentation](code/backend/API_Documentation.md)
* [Frontend notes](code/frontend/README.md) and [UI design](code/frontend/UI_Design.md)
* [System architecture](Reports/CptS421_Report/03_System_Architecture.md) and [database design](Reports/CptS421_Report/04_Design_Specification.md)
* [Test strategy](testing/test_strategy.md)

## License

This project uses the MIT license. See the `LICENSE` file.
