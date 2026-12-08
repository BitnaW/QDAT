# 5. Risk Analysis & Ethical Considerations

## 5.1 Technical & Project Risks

| Risk ID | Risk Description | Likelihood | Impact | Mitigation Strategy |
| :--- | :--- | :--- | :--- | :--- |
| **R-1** | **Volatile In-Memory Storage:** All documents, embeddings, codes, and annotations are currently stored in Python memory and lost on backend restart. | High | High | Structured all Pydantic schemas and field names (`start_char`, `end_char`, `status`) to mirror the planned PostgreSQL + `pgvector` schema; prioritized persistence as the top Sprint 4 / CptS 423 deliverable. |
| **R-2** | **Noisy Text in Parsed PDFs/DOCX:** Page headers, footers, and page numbers can be segmented as sentences and pollute search or theme clusters. | Medium | Medium | Documented as a known limitation in Sprint 3; scheduled heuristic header/footer filtering in the document parser for next semester. |
| **R-3** | **Late Feature Branch Integration:** Long-lived feature branches delayed integration testing late in Sprint 3. | Medium | Medium | Adopted weekly branch merges onto `main` and maintained a 64-test `pytest` regression suite to catch integration issues immediately. |
| **R-4** | **First-Run Model Download Dependency:** Downloading `all-MiniLM-L6-v2` requires internet access on initial setup. | Low | Medium | Documented first-run setup clearly in `README.md` and abstracted the embedding loader (`QDAT_EMBEDDING_MODEL`) so local pre-cached model directories can be mounted in air-gapped environments. |
| **R-5** | **Embedding Model Bias or Domain Mismatch:** A single general-purpose model (`all-MiniLM-L6-v2`) may underperform on specialized policy jargon. | Medium | Low | Built a pluggable model registry (`app/embedding/`) to benchmark alternative local embedding models with DGSS datasets in CptS 423. |

## 5.2 Ethical & Privacy Considerations
* **Protection of Human Subjects & IRB Data:** Qualitative interviews often contain personally identifiable information (PII) and sensitive narratives. By processing all text and embeddings locally on the researcher's workstation, QDAT eliminates third-party cloud exposure and supports Institutional Review Board (IRB) data-security compliance.
* **Human-in-the-Loop Epistemic Responsibility:** Automated clustering and similarity ranking can surface spurious correlations or reflect semantic biases present in pre-trained language models. QDAT enforces strict human-in-the-loop governance: every deductive match and inductive theme is staged as a `pending` suggestion and requires explicit researcher approval before becoming part of the coded dataset.
* **Auditability & Transparency:** Every coded passage and AI suggestion retains exact character offsets (`start_char`, `end_char`) into the unmodified source document, preventing AI fabrication and ensuring researchers can verify context before citing findings.
* **AI-Assisted Development Disclosure:** Portions of boilerplate and test scaffolding were developed with AI coding assistants; all generated code was reviewed, tested against the 64-test suite, and verified by the team.