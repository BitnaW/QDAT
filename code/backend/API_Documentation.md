# QDAT Backend API

The backend is a FastAPI app served at `http://localhost:8000`. Every endpoint is under `/api`. Interactive docs are at `/docs` while the server runs.

All data is saved in a local SQLite file (`data/qdat.db`, or the path in `QDAT_DB_PATH`) and is still there after the server restarts. Errors return JSON of the form `{"detail": "..."}` (validation errors return FastAPI's usual list of problems).

## Existing endpoints

- `GET /api/health`: returns `{"status": "ok", ...}` when the backend is running.
- `POST /api/documents/parse`: multipart `file` (.txt, .md, .pdf, .docx); returns the text's sentences with `start_char` / `end_char` offsets without storing anything. 415 unsupported type, 422 empty document.
- `POST /api/documents`: multipart `file`; parses, embeds and stores the document, returns `{id, filename, character_count, sentence_count, code_count, passage_count, suggestion_count, coverage, note_count}`. A new document has all zeros.
- `GET /api/documents`: lists stored documents (same shape as above). The coding fields: `code_count` distinct codes with an accepted passage, `passage_count` accepted passages, `suggestion_count` pending AI suggestions, `coverage` share (0 to 1, 4 places) of the document's characters inside an accepted passage (overlaps counted once), `note_count` notes about the document.
- `GET /api/documents/{document_id}`: one document including its full `text`. 404 if unknown.
- `DELETE /api/documents/{document_id}`: deletes the document, its sentences, and every annotation and rejected suggestion in it. 204 on success, 404 if unknown.
- `GET /api/documents/{document_id}/summary?sentences=3`: extractive summary. Returns `{document_id, sentences: [{index, text, start_char, end_char}]}`: the `sentences` (1 to 20, default 3) closest in meaning to the document as a whole, in reading order. 404 if unknown.
- `POST /api/search`: body `{query, top_k?, threshold?, max_threshold?}`; returns the stored sentences most similar in meaning to the query whose similarity is between `threshold` (default 0) and `max_threshold` (default 1). 400 if the query is empty or `max_threshold` is below `threshold`.

## Projects

Each project has its own database file, so its documents, codes, annotations and undo history are kept apart from other projects. `projects.json`, next to the default database, lists the projects and remembers which one is open. The first time the backend starts with this feature, the existing database becomes the default project, "My project". New projects are saved as `projects/<id>.db` in the same folder. All other endpoints work on the open project.

- `GET /api/projects`: `{active_id, projects: [{id, name, created_at}]}`.
- `POST /api/projects`: body `{name}`; creates an empty project, opens it, and returns the list as above. 409 if another project has the same name (case ignored), 422 if the name is empty.
- `POST /api/projects/{project_id}/open`: opens a project and returns the list. 404 if unknown.
- `PATCH /api/projects/{project_id}`: body `{name}`; renames a project. Same errors as creating.

Project actions are not undo steps.

## Undo and redo

Every request that changes saved data (any `POST`, `PATCH` or `DELETE` above that writes something) is recorded as one step. Requests that only read, such as search and theme discovery, and requests that fail are not recorded. Up to 100 steps are kept, in memory only, so the history is empty after a restart.

- `GET /api/history`: `{can_undo, can_redo, undo_label, redo_label}`. The labels name the action, for example `"delete code"`.
- `POST /api/undo`: reverses the newest step and returns the same fields plus `done`, the label of the step that was undone. 409 if there is nothing to undo.
- `POST /api/redo`: repeats the step undone last, with the same response. 409 if there is nothing to redo. Any new change clears the redo steps.

How it works: SQLite triggers (in `app/history.py`) write the statement that reverses each row change into a temporary log, and undo runs a step's statements in reverse order.

## Codes (codebook)

A code object:

```json
{
  "id": "6f1c0f7e2b5c4c1a9d0e3b7a8c9d1e2f",
  "name": "Internet access",
  "description": "Getting and staying online",
  "color": "#2f7f78",
  "parent_id": null,
  "is_ai_generated": false,
  "created_at": "2026-11-30T20:15:00.000000Z",
  "reference_count": 3,
  "suggestion_count": 1
}
```

`reference_count` counts accepted (verified) annotations with this code; `suggestion_count` counts unreviewed AI suggestions.

### `GET /api/codes`

Returns every code in creation order.

### `POST /api/codes`

Request:

```json
{ "name": "Internet access", "description": "Getting and staying online", "color": "#2f7f78", "parent_id": null }
```

Only `name` is required (1 to 120 characters, not only whitespace; surrounding spaces are removed). `color` must look like `#rrggbb`; if omitted, the next color from the default palette is used. Returns **201** with the code object.

Errors: **409** a code with the same name (ignoring case) already exists under the same parent; **404** unknown `parent_id`; **422** invalid fields.

### `PATCH /api/codes/{code_id}`

Send only the fields to change, for example:

```json
{ "name": "Broadband", "parent_id": null }
```

Omitted fields are unchanged. `"description": null` clears the description and `"parent_id": null` moves the code to the top level. Returns the updated code object.

Errors: **404** unknown code or parent; **409** duplicate name; **400** the new parent is the code itself or one of its descendants; **422** invalid fields.

### `DELETE /api/codes/{code_id}`

Deletes the code, all of its child codes, and every annotation on any of them. Returns **204**. **404** if unknown.

Add `?move_to={other_code_id}` to keep the passages: they move to that code first (a span that code already has is kept once). **404** if `move_to` is unknown, **400** if it is the code being deleted or one of its children.

### `POST /api/codes/{code_id}/merge`

Body `{source_ids: [...]}`. Merges the source codes into this code: every passage moves here (a span this code already has is kept once, and stays accepted if either copy was), child codes of the sources move under this code, rejected suggestions carry over, and the sources are deleted. Returns the merged code. **404** unknown code, **400** a source is this code or one of the codes above it, **409** a moved child code would have the same name as a child code already here.

### `POST /api/codes/{code_id}/split`

Body `{name, description?, color?, annotation_ids: [...]}`. Creates a new code with the same parent and moves the listed passages of this code to it. Returns the new code with **201**. **404** unknown code or annotation, **400** an annotation belongs to another code, **409** a sibling already has that name.

## Annotations (coded passages)

### `POST /api/annotations/reassign`

Body `{ids: [...], code_id}`. Moves passages to another code. Returns `{updated, missing}`. **404** if the code is unknown.

An annotation object:

```json
{
  "id": "0c9e7d2a6b3f4e1d8a5c2b9f7e6d4c3a",
  "document_id": "a1b2c3d4e5f60718293a4b5c6d7e8f90",
  "code_id": "6f1c0f7e2b5c4c1a9d0e3b7a8c9d1e2f",
  "start_char": 0,
  "end_char": 32,
  "selected_text": "Our internet connection is slow.",
  "confidence_score": 1.0,
  "is_ai_suggested": false,
  "is_verified": true,
  "notes": null,
  "created_at": "2026-11-30T20:16:00.000000Z",
  "status": "accepted",
  "code_name": "Internet access",
  "code_color": "#2f7f78",
  "filename": "interview1.txt"
}
```

`status` is `"suggested"` while `is_verified` is false and `"accepted"` once it is true. Manual annotations are always accepted with `confidence_score` 1.0. AI suggestions start as suggested, with `confidence_score` between 0 and 1.

### `GET /api/annotations`

Optional query parameters, combined with AND: `document_id`, `code_id`, `status` (`suggested` or `accepted`). Results are grouped by document (in the order documents were first annotated) and sorted by `start_char` within each document.

Example: `GET /api/annotations?document_id=a1b2...&status=suggested`

Errors: **422** if `status` is not `suggested` or `accepted`.

### `POST /api/annotations`

Codes a passage by hand. Request:

```json
{ "document_id": "a1b2...", "code_id": "6f1c...", "start_char": 0, "end_char": 32, "notes": "optional" }
```

`selected_text` is taken from the document text between the offsets. Returns **201** with the annotation (accepted, not AI suggested).

Errors: **404** unknown document or code; **422** unless `0 <= start_char < end_char <= document length`.

### `PATCH /api/annotations/{annotation_id}`

Accept a suggestion or change notes. Send only what changes:

```json
{ "is_verified": true }
```

`"notes": null` clears the notes. Returns the updated annotation. **404** if unknown.

### `DELETE /api/annotations/{annotation_id}`

Removes the annotation. The same passage may be suggested again later. Returns **204**. **404** if unknown.

### `POST /api/annotations/{annotation_id}/reject`

Rejects an AI suggestion: removes it and remembers the code, document and offsets so the same passage is not suggested again for that code. Returns **204**.

Errors: **404** unknown annotation; **400** the annotation is not an AI suggestion (use `DELETE` instead).

### `POST /api/annotations/bulk`

Accept or reject several annotations at once. Request:

```json
{ "ids": ["0c9e...", "7b1d..."], "action": "accept" }
```

`action` is `accept` (marks each as verified) or `reject` (removes each one and remembers its passage, like the reject endpoint). Response:

```json
{ "updated": 1, "missing": ["7b1d..."] }
```

Unknown ids are listed in `missing` instead of failing the request. **422** if `ids` is empty or `action` is invalid.

## Autocoding

### `POST /api/autocode/deductive`

Suggests stored sentences for codes that already exist (deductive coding). Each code is described by `"name: description"` (or just the name) plus the text of its accepted annotations. Every stored sentence is compared with that description by meaning, and the best matches are saved as AI suggestions (`status: "suggested"`) for the researcher to accept or reject.

Running it again replaces the earlier unverified suggestions of the selected codes (only within `document_ids`, if given). Accepted and manual annotations are never touched. A sentence that already has the code (any overlap) or that was rejected for the code is never suggested.

Request (all fields optional):

```json
{ "code_ids": null, "document_ids": null, "threshold": 0.40, "top_k_per_code": 25 }
```

- `code_ids`: codes to run; `null` runs every code.
- `document_ids`: documents to search; `null` searches every document.
- `threshold`: minimum similarity, -1 to 1 (default 0.40).
- `top_k_per_code`: most suggestions per code, 1 to 500 (default 25); `null` for no limit.

Response: one entry per selected code, in codebook order, even when it has no suggestions. Suggestions are annotation objects (see above), best score first; `confidence_score` is the similarity clamped to 0..1.

```json
{
  "threshold": 0.4,
  "results": [
    {
      "code_id": "6f1c...",
      "code_name": "Internet access",
      "suggestion_count": 1,
      "suggestions": [
        {
          "id": "0c9e...",
          "document_id": "a1b2...",
          "code_id": "6f1c...",
          "start_char": 22,
          "end_char": 60,
          "selected_text": "Our broadband connection drops often.",
          "confidence_score": 0.82,
          "is_ai_suggested": true,
          "is_verified": false,
          "notes": null,
          "created_at": "2026-11-30T21:00:00.000000Z",
          "status": "suggested",
          "code_name": "Internet access",
          "code_color": "#2f7f78",
          "filename": "interview1.txt"
        }
      ]
    },
    { "code_id": "9d3e...", "code_name": "Cost barriers", "suggestion_count": 0, "suggestions": [] }
  ]
}
```

Errors: **400** "Create at least one code first" when the codebook is empty; **400** "Upload documents first" when no sentences are stored; **404** for an unknown code or document id (the message names it); **422** invalid fields.

### `POST /api/autocode/themes`

Groups stored sentences with similar meaning into candidate themes (inductive coding). Each theme is labelled with up to three keywords taken from its own sentences and lists the sentences closest to its centre as exemplars. Nothing is saved; use `/api/autocode/themes/accept` to turn a theme into a code. Results are the same every time for the same data.

Request (all fields optional):

```json
{
  "document_ids": null,
  "similarity_threshold": 0.35,
  "n_clusters": null,
  "min_cluster_size": 3,
  "min_words": 4,
  "exclude_coded": true,
  "max_themes": 20
}
```

- `document_ids`: documents to use; `null` uses every document.
- `similarity_threshold` (between 0 and 1, exclusive): how alike sentences in one theme must be on average. Higher gives smaller, tighter themes.
- `n_clusters` (at least 2): form exactly this many groups instead; `similarity_threshold` is then ignored.
- `min_cluster_size` (at least 2): smaller groups are dropped and counted in `unclustered_count`.
- `min_words` (at least 1): shorter sentences such as "Yes." are skipped.
- `exclude_coded`: skip sentences that overlap an accepted annotation.
- `max_themes` (1 to 100): keep at most this many themes, largest first.

Response:

```json
{
  "sentence_count": 12,
  "unclustered_count": 0,
  "themes": [
    {
      "id": "theme-1",
      "label": "connection / internet / slow",
      "keywords": ["connection", "internet", "slow"],
      "size": 4,
      "exemplars": [
        {
          "document_id": "a1b2...",
          "filename": "interview1.txt",
          "start_char": 0,
          "end_char": 39,
          "text": "The internet connection keeps dropping.",
          "similarity": 0.98
        }
      ],
      "members": [ "...all members, same shape as exemplars, most similar first..." ]
    }
  ]
}
```

`sentence_count` is the number of sentences considered; `unclustered_count` is how many of them ended up in no kept theme. Themes are numbered `theme-1`, `theme-2`, ... by size, largest first. A theme with no usable keywords is labelled `Theme N`.

Errors: **400** "Upload documents first" when nothing is stored; **404** unknown document id; **422** "Too many sentences to cluster (N). Select fewer documents." above 5000 sentences, or `n_clusters` larger than the number of sentences.

### `POST /api/autocode/themes/accept`

Creates a new AI-generated code (`is_ai_generated: true`) from a theme and adds each member sentence as a suggestion (`status: "suggested"`, `confidence_score` = the member's similarity, clamped to 0..1) for the researcher to review. Every member is checked first, so a bad request creates nothing.

Request:

```json
{
  "name": "Connectivity",
  "description": "Problems getting online",
  "color": null,
  "members": [
    { "document_id": "a1b2...", "start_char": 0, "end_char": 39, "similarity": 0.98 }
  ]
}
```

`name` (1 to 120 characters) and at least one member are required. `color` is optional (`#rrggbb`).

Response **201**:

```json
{
  "code": {
    "id": "6f1c...",
    "name": "Connectivity",
    "description": "Problems getting online",
    "color": "#2f7f78",
    "parent_id": null,
    "is_ai_generated": true,
    "created_at": "2026-11-30T21:10:00.000000Z",
    "reference_count": 0,
    "suggestion_count": 1
  },
  "suggestions_created": 1
}
```

Errors: **409** a top-level code with that name already exists; **404** unknown document; **422** offsets outside `0 <= start_char < end_char <= document length`, or invalid fields.

## Notes

Memos about the whole project, one document or one code. Adding, editing and deleting a note can each be undone. A note about a document or code that was deleted is hidden, and comes back if that delete is undone.

### `GET /api/notes`

Optional query parameters: `target_type` (`project`, `document` or `code`) and `target_id`. Returns notes, most recently saved first:

```json
[
  {
    "id": "a41c...",
    "target_type": "document",
    "target_id": "0b9e...",
    "target_name": "interview.pdf",
    "title": "Setting",
    "body": "Rural county, interviewed in winter.",
    "created_at": "2026-12-08T05:06:00+00:00",
    "updated_at": "2026-12-08T05:06:00+00:00"
  }
]
```

### `POST /api/notes`

Body: `{"target_type": "project" | "document" | "code", "target_id": "...", "title": "...", "body": "..."}`. `target_id` is ignored for `project`. Returns **201** with the note. Errors: **404** unknown document or code.

### `PATCH /api/notes/{note_id}`

Body: `{"title": "...", "body": "..."}`. Either field can be left out. Errors: **404** unknown note.

### `DELETE /api/notes/{note_id}`

Returns **204**. Errors: **404** unknown note.

## Reports

Read-only views across the project. Only accepted passages are counted; pending autocode suggestions are not.

### `GET /api/reports/matrix`

The code-by-document matrix: `documents` (`id`, `filename`), `codes` (`id`, `name`, `color`, `parent_id`), `cells` (`code_id`, `document_id`, `count`, only for counts above zero) and `max_count`.

### `GET /api/reports/summary`

`document_count`, `code_count`, `passage_count`, `pending_suggestions`; `codes` with `passages`, `documents` and up to three `examples` (`document_id`, `filename`, `text`, `start_char`, `end_char`), taken from different documents first; `documents` with their `passages` and number of `codes` used; and the project's `notes`.

### CSV exports

`GET /api/reports/matrix.csv` (one row per code, one column per document), `GET /api/reports/summary.csv` (each code with its counts and example quotes) and `GET /api/reports/passages.csv` (every accepted passage with its code and document). Files are UTF-8 with a byte order mark so Excel opens them correctly.
