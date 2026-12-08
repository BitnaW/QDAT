"""Notes, the code-by-document matrix and the project report."""

import csv
import io


def _code(client, name):
    response = client.post("/api/codes", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _annotate(client, doc, code, phrase):
    start = doc_text(client, doc).index(phrase)
    response = client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": start, "end_char": start + len(phrase)},
    )
    assert response.status_code == 201, response.text


def doc_text(client, doc):
    return client.get(f"/api/documents/{doc['id']}").json()["text"]


def test_notes_crud_and_filters(client, upload):
    doc = upload("a.txt", "Rent is high. Internet is slow.")
    code = _code(client, "Housing")
    project_note = client.post("/api/notes", json={"title": "Plan", "body": "Interview more people"}).json()
    assert project_note["target_type"] == "project" and project_note["target_name"] == "Project"
    doc_note = client.post("/api/notes", json={"target_type": "document", "target_id": doc["id"], "body": "Rural"}).json()
    assert doc_note["target_name"] == "a.txt"
    client.post("/api/notes", json={"target_type": "code", "target_id": code["id"], "title": "Scope"})

    assert len(client.get("/api/notes").json()) == 3
    only_doc = client.get("/api/notes", params={"target_type": "document", "target_id": doc["id"]}).json()
    assert [n["id"] for n in only_doc] == [doc_note["id"]]

    edited = client.patch(f"/api/notes/{doc_note['id']}", json={"title": " Setting ", "body": "Rural county"}).json()
    assert edited["title"] == "Setting" and edited["body"] == "Rural county"
    assert client.delete(f"/api/notes/{project_note['id']}").status_code == 204
    assert client.get(f"/api/notes").json().__len__() == 2
    assert client.patch(f"/api/notes/{project_note['id']}", json={"body": "x"}).status_code == 404


def test_note_needs_an_existing_target(client):
    response = client.post("/api/notes", json={"target_type": "code", "target_id": "missing"})
    assert response.status_code == 404


def test_notes_are_undoable_and_follow_their_document(client, upload):
    doc = upload("a.txt", "Rent is high.")
    note = client.post("/api/notes", json={"target_type": "document", "target_id": doc["id"], "body": "Memo"}).json()
    client.patch(f"/api/notes/{note['id']}", json={"body": "Changed"})
    assert client.get("/api/history").json()["undo_label"] == "edit note"
    client.post("/api/undo")
    assert client.get("/api/notes").json()[0]["body"] == "Memo"

    # Deleting the document hides its notes; undoing the delete brings them back.
    client.delete(f"/api/documents/{doc['id']}")
    assert client.get("/api/notes").json() == []
    client.post("/api/undo")
    assert [n["body"] for n in client.get("/api/notes").json()] == ["Memo"]


def test_matrix_counts_accepted_passages(client, upload):
    a = upload("a.txt", "Rent is high. Rent keeps rising. Internet is slow.")
    b = upload("b.txt", "Internet drops often.")
    housing, internet = _code(client, "Housing"), _code(client, "Internet")
    _annotate(client, a, housing, "Rent is high.")
    _annotate(client, a, housing, "Rent keeps rising.")
    _annotate(client, a, internet, "Internet is slow.")
    _annotate(client, b, internet, "Internet drops often.")

    matrix = client.get("/api/reports/matrix").json()
    cells = {(c["code_id"], c["document_id"]): c["count"] for c in matrix["cells"]}
    assert cells == {(housing["id"], a["id"]): 2, (internet["id"], a["id"]): 1, (internet["id"], b["id"]): 1}
    assert matrix["max_count"] == 2
    assert [d["filename"] for d in matrix["documents"]] == ["a.txt", "b.txt"]

    rows = list(csv.reader(io.StringIO(client.get("/api/reports/matrix.csv").text.lstrip("﻿"))))
    assert rows == [["Code", "a.txt", "b.txt", "Total"], ["Housing", "2", "0", "2"], ["Internet", "1", "1", "2"]]


def test_report_summary_and_csv(client, upload):
    a = upload("a.txt", "Rent is high. Internet is slow.")
    b = upload("b.txt", "Internet drops often.")
    internet = _code(client, "Internet")
    _code(client, "Unused")
    _annotate(client, a, internet, "Internet is slow.")
    _annotate(client, b, internet, "Internet drops often.")
    client.post("/api/notes", json={"title": "Plan", "body": "More interviews"})

    report = client.get("/api/reports/summary").json()
    assert (report["document_count"], report["code_count"], report["passage_count"]) == (2, 2, 2)
    first = report["codes"][0]
    assert first["passages"] == 2 and first["documents"] == 2
    assert {e["filename"] for e in first["examples"]} == {"a.txt", "b.txt"}
    assert report["codes"][1]["passages"] == 0
    assert [d["passages"] for d in report["documents"]] == [1, 1]
    assert [n["title"] for n in report["notes"]] == ["Plan"]

    summary = client.get("/api/reports/summary.csv")
    assert summary.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(summary.text.lstrip("﻿"))))
    assert rows[1][:5] == ["Internet", "", "", "2", "2"]
    passages = list(csv.reader(io.StringIO(client.get("/api/reports/passages.csv").text.lstrip("﻿"))))
    assert passages[1] == ["Internet", "a.txt", "Internet is slow.", "14", "31"]
