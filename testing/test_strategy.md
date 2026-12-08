# Test Strategy

## Approach

The backend is tested with pytest, using a small fake embedding model so tests are fast, repeatable, and do not need to download the real model. The frontend and the full flow with the real model are checked by hand, and the clients reviewed search on their own example documents during the November 3 demo.

## Running the tests

```bash
cd code/backend
pip install -r requirements-dev.txt
pytest
```

Result at the end of Sprint 3 was 102 tests passed in a few seconds.

## What is covered

| Test file | Tests | What it checks |
|---|---|---|
| test_parser.py | 10 | Sentence splitting with abbreviations, offsets that always match the original text, reading txt, docx, and pdf files, joining wrapped PDF lines, rejecting unsupported or empty files, and the parse endpoint |
| test_coding_store.py | 16 | Creating, updating, and deleting codes, default colors, duplicate names among siblings, parent cycles, cascading deletes, annotation filters, rejected suggestions not coming back, and counts |
| test_coding_api.py | 14 | The codes and annotations endpoints, status codes for missing or invalid data, accepting and rejecting suggestions, and bulk actions |
| test_autocoding_deductive.py | 13 | Building code prototypes, ranking sentences per code, threshold and top k limits, re-running replaces only unreviewed suggestions, manual and rejected spans not suggested again, filters, and errors |
| test_autocoding_themes.py | 14 | Grouping sentences into themes, keywords, cluster size limits, repeatable results, excluding coded sentences, accepting a theme, and errors for bad input |
| test_code_refactoring.py | 7 | Merging and splitting codes, moving passages, and related errors |
| test_documents_api.py | 5 | Deleting documents, document summaries, and the search similarity range |
| test_history.py | 9 | Undo and redo of uploads, codes, annotations, and themes, and the step limit |
| test_notes_reports.py | 5 | Notes, undoing them, the matrix counts, and the report and CSV exports |
| test_persistence.py | 4 | Data surviving a restart and failed changes not being saved |
| test_projects.py | 5 | Keeping projects separate, remembering the open project, and project name errors |
| test_embedding_service.py | manual script | Prints similarity scores from the real MiniLM model for sample sentences |

## Types of testing

* **Unit tests** cover the parser, the stores, and the autocoding logic.
* **API tests** call the endpoints through FastAPI's test client with fresh temporary data for every test.
* **Manual system testing** uploads documents in the interface, searches, codes passages, and runs both autocoding modes.
* **Client validation** happened on November 3, when the clients reviewed search results on documents they supplied. Their feedback shaped the Sprint 3 work.

## Key observations

* Search quality is acceptable for a first model but can improve, and the clients found how sentences are compared confusing.
* Page headers and other irrelevant text from PDFs can appear in results.

## Testing challenges and how we handled them

* **The real model is large and slow to load.** Tests use a fake keyword model, and a separate manual script checks the real one.
* **Autocoding must be repeatable.** Theme discovery uses no random steps, and a test checks that two runs give identical themes.

## Not yet covered

* Automated frontend tests
* Automated tests with the real embedding model
* Manual end-to-end testing of project switching, undo and redo, and highlight coding in the interface has been minimal
* The Windows installer has had minimal testing
* Performance tests with large documents
