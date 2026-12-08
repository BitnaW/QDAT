# Test Strategy

## Approach

The backend is tested with pytest, using a small fake embedding model so tests are fast, repeatable, and do not need to download the real model. The frontend and the full flow with the real model are checked by hand, and the clients reviewed search on their own example documents during the November 3 demo.

## Running the tests

```bash
cd code/backend
pip install -r requirements-dev.txt
pytest
```

Result at the end of Sprint 3 was 64 tests passed in about a second.

## What is covered

| Test file | Tests | What it checks |
|---|---|---|
| test_parser.py | 7 | Sentence splitting with abbreviations, offsets that always match the original text, reading txt, docx, and pdf files, rejecting unsupported or empty files, and the parse endpoint |
| test_coding_store.py | 16 | Creating, updating, and deleting codes, default colors, duplicate names among siblings, parent cycles, cascading deletes, annotation filters, rejected suggestions not coming back, and counts |
| test_coding_api.py | 14 | The codes and annotations endpoints, status codes for missing or invalid data, accepting and rejecting suggestions, and bulk actions |
| test_autocoding_deductive.py | 13 | Building code prototypes, ranking sentences per code, threshold and top k limits, re-running replaces only unreviewed suggestions, manual and rejected spans not suggested again, filters, and errors |
| test_autocoding_themes.py | 14 | Grouping sentences into themes, keywords, cluster size limits, repeatable results, excluding coded sentences, accepting a theme, and errors for bad input |
| test_embedding_service.py | manual script | Prints similarity scores from the real MiniLM model for sample sentences |

## Types of testing

* **Unit tests** cover the parser, the stores, and the autocoding logic.
* **API tests** call the endpoints through FastAPI's test client with fresh empty stores for every test.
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
* Tests for a database layer, which will be added when persistence is built
* Performance tests with large documents
