# Qualitative Data Analysis Tool (QDAT)

## Project summary

### One sentence description of the project

QDAT is a local, privacy focused tool that helps researchers organize, search, and code qualitative documents by meaning, without sending their data to any outside service.

### Additional information about the project

QDAT is being built for the Washington State University Division of Governmental Studies and Services (DGSS).

Researchers often have to read through large piles of survey responses, interview transcripts, and discussion notes to find recurring ideas and themes. Doing that by hand takes a long time, and general purpose AI tools can put sensitive data at risk or make it hard to see where an answer came from. QDAT runs entirely on the researcher's own computer. It breaks documents into sentences, turns each sentence into an embedding that represents its meaning, and lets the researcher search for related passages even when the exact words differ. Researchers can code passages by hand, ask QDAT to suggest passages for their codes, or let it discover themes. Every result links back to its original document and text location.

Project goals

* **Secure data processing.** Keep research data local and never send document contents to external services.
* **Automated coding.** Group related passages and suggest codes using machine learning.
* **Document management.** Upload and organize multiple documents in a project.
* **Semantic search.** Find passages by meaning instead of exact keywords.
* **Source traceability.** Link codes and search results back to the original text.
* **Code management.** Review, rename, merge, split, and organize codes.
* **Research summaries.** Show recurring themes across documents.
* **Usability.** An interface modeled on NVivo so researchers can pick it up quickly.

Current status (end of Sprint 3)

* Document upload and parsing for .txt, .md, .pdf, and .docx files, with the start and end position of every sentence
* Local embeddings with the all-MiniLM-L6-v2 model and semantic search with similarity controls
* A codebook with nested, colored codes
* Manual coding of passages found by search, with accepted passages highlighted in the document reader
* Autocoding suggestions for existing codes, and theme discovery that groups similar sentences
* Jump to the exact location of any result in its source document
* 64 automated backend tests

Data is currently kept in memory, so documents, codes, and annotations are lost when the backend restarts. A PostgreSQL and pgvector storage layer is planned for next semester.

Planned features that are not built yet include saved projects, coding by selecting text in the reader, merging and splitting codes, and document summaries.

## Installation

### Prerequisites

* Git
* Python 3.10 to 3.13 (3.12 is recommended). Newer versions such as 3.14 cannot install the pinned packages without a C compiler
* Node.js 18 or newer, which includes npm
* An internet connection for the first setup, to download the Python packages and the embedding model
* A few gigabytes of free disk space, because the machine learning libraries and model are large

No database is needed yet.

### Add-ons

* **FastAPI and Uvicorn** run the backend API.
* **sentence-transformers** runs the all-MiniLM-L6-v2 embedding model on the researcher's own machine.
* **pysbd** splits text into sentences, **pypdf** reads PDF files, and **python-docx** reads Word files.
* **NumPy and scikit-learn** compare embeddings and cluster sentences into themes.
* **React, React Router, Vite, and Tailwind CSS** make up the frontend.
* **pytest and httpx** run the backend tests.

### Installation Steps

Clone the repository.

```bash
git clone https://github.com/BitnaW/QDAT.git
cd QDAT
```

Set up and start the backend on macOS or Linux.

```bash
cd code/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

On Windows PowerShell, use these lines to create and activate the environment, then run the same pip and uvicorn commands.

```powershell
cd code\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

The pip install can take several minutes. The backend loads the embedding model when it starts, and the first start also downloads the model, so wait until the terminal says that application startup is complete. Later starts are faster and work offline.

Set up and start the frontend in a second terminal, starting from the repository root.

```bash
cd code/frontend
npm install
npm run dev
```

On Windows PowerShell, use `npm.cmd install` and `npm.cmd run dev` if scripts are blocked.

Open the address Vite prints, usually http://localhost:5173. The backend runs at http://127.0.0.1:8000. Opening http://127.0.0.1:8000/api/health should show a status of ok, and http://127.0.0.1:8000/docs shows the interactive API documentation.

Opening http://127.0.0.1:8000 by itself shows "Not Found", which is normal because the backend has no home page. Use the addresses above.

To check that everything works, import a short .txt file on the Files page, then search for a phrase from it on the Search page.

To run the backend tests, install the test packages with the virtual environment active. The tests use a small fake embedding model, so they run in a few seconds and need no database and no model download.

```bash
cd code/backend
pip install -r requirements-dev.txt
pytest
```

## Functionality

1. **Files.** Import one or more .txt, .md, .pdf, or .docx files. Each file shows its sentence and character counts, and clicking it opens the full text.
2. **Search.** Type a word or phrase. QDAT returns sentences with similar meaning, ranked by similarity. The minimum similarity slider changes how strict the match is, and the maximum results slider limits how many are shown. Clicking a result opens the document at that passage.
3. **Codebook.** Create codes with a name, description, color, and optional parent. Select a code to see every passage coded with it, and click a passage to jump to it.
4. **Manual coding.** From search results, choose a code to apply it to a passage. Coded passages are highlighted in the document reader in the code's color.
5. **Autocode, Suggest from codebook.** Choose codes and documents and run it. QDAT finds the sentences that best match each code and lists them as suggestions. Accept or reject them one at a time or in bulk.
6. **Autocode, Discover themes.** QDAT groups similar sentences into candidate themes with keywords and example sentences. Accepting a theme creates a new AI generated code and its suggestions.

## Known Problems

* Everything is stored in memory. Restarting the backend removes all documents, codes, and annotations, and the file list will be empty even if the page looks the same.
* Passages cannot yet be coded by selecting text directly in the document reader, only from search results and suggestions.
* Page headers, footers, and other irrelevant text in PDFs and Word files can appear as search results.
* Only the all-MiniLM-L6-v2 model is available, so other models have not been compared.
* Document summaries and removing individual results from a search are not built.
* The New Project button only shows a message because project storage does not exist yet.
* If Vite starts on a port other than 5173 or 3000, the backend will block its requests because of its CORS settings.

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
* [System architecture](Reports/CptS421_Report/03_System_Architecture.md) and [data model](Reports/CptS421_Report/04_Design_Specification.md)
* [Progress report](Reports/CptS421_Report/06_Progress_Report.md)
* [Test strategy](testing/test_strategy.md)

## License

This project uses the MIT license. See the `LICENSE` file.