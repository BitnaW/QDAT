# QDAT Backend

The Python backend for QDAT. It is a FastAPI server that parses documents into sentences, embeds them locally, searches by meaning, and stores codes and coded passages. Everything runs on the local machine, and data is saved in local SQLite files so it persists between runs.

## Layout

* `app/main.py` holds the document and search endpoints and starts the app
* `app/parser.py` reads .txt, .md, .pdf, and .docx files and splits them into sentences with character positions
* `app/embedding/` is the embedding model interface, the MiniLM model, and a registry for swapping models
* `app/db.py` is the SQLite database and its tables
* `app/projects.py` manages multiple projects, each in its own database file
* `app/history.py` is undo and redo
* `app/notes.py` is research notes
* `app/reports.py` is the code-by-document matrix, project report, and CSV exports
* `app/search/store.py` stores documents, sentences, and vectors, and finds the closest sentences to a query
* `app/coding/` is the codebook and annotation store and its API
* `app/autocoding/` is deductive autocoding, theme discovery, and their API
* `tests/` holds 102 pytest tests

## Running it locally

On macOS or Linux

```bash
cd code/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

On Windows PowerShell

```powershell
cd code\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

If PowerShell blocks `Activate.ps1`, run this once and try activating again

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

You can also skip activation by calling the environment's Python directly

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The server loads the all-MiniLM-L6-v2 model at startup, so the first start downloads the model and takes a while. It then runs at <http://127.0.0.1:8000>.

To use a different registered model, set the `QDAT_EMBEDDING_MODEL` environment variable.

## Where data is saved

The first project is saved in `data/qdat.db`, new projects in `data/projects/`, and the project list in `data/projects.json`. The `data/` folder is ignored by git. Set the `QDAT_DB_PATH` environment variable to keep them somewhere else. The files are not encrypted. Undo history is cleared when the server restarts.

## Test endpoint

Go to <http://127.0.0.1:8000/api/health> in a browser. If everything is working, it should return

```json
{
  "status": "ok",
  "message": "QDAT backend is running"
}
```

FastAPI also provides automatic API documentation at <http://127.0.0.1:8000/docs>.

## Document parsing endpoint

`POST /api/documents/parse` accepts a file upload (`.txt`, `.md`, `.pdf`, `.docx`) and returns every sentence with its position in the extracted text. The field names match the database columns.

```json
{
  "filename": "interview1.txt",
  "character_count": 82,
  "sentence_count": 2,
  "sentences": [
    { "index": 0, "text": "I felt supported.", "start_char": 0, "end_char": 17 }
  ]
}
```

`text[start_char:end_char]` is always exactly the sentence text. Unsupported file types return 415 and empty documents return 422. Parsing runs entirely locally.

## Running the tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

The tests use a fake keyword embedding model and never load the real one. `tests/test_embedding_service.py` is a manual script that downloads the real MiniLM model, so `pytest` skips it. Run it with `python -m tests.test_embedding_service`.

## More documentation

See [API_Documentation.md](API_Documentation.md) for every endpoint, and the architecture and data model documents in `Reports/CptS421_Report`.