# 1. Problem Statement

## 1.1 Background & Client Context
Researchers at the Washington State University Division of Governmental Studies and Services (DGSS) routinely analyze qualitative datasets including focus group transcripts, semi-structured interviews, and open-ended public policy survey responses. In applied social science and government research, teams must systematically identify recurring themes, synthesize participant perspectives, and link every analytical claim back to verbatim evidence.

## 1.2 Limitations of Current Workflows
* **High Manual Overhead:** Existing qualitative tools such as NVivo and ATLAS.ti require researchers to read every transcript line by line and manually assign codes. As document counts grow, manual coding becomes a major bottleneck and introduces fatigue-related inconsistency.
* **Keyword-Only Search Constraints:** Standard keyword search fails when participants describe the same concept using different phrasing or domain vocabulary, causing researchers to miss relevant passages.
* **Privacy & Confidentiality Risks of Cloud AI:** Commercial large language models (LLMs) and cloud-hosted AI assistants can summarize or classify text quickly, but uploading sensitive interview transcripts, IRB-protected data, or confidential agency records to third-party servers violates privacy and data governance requirements.
* **Lack of Verbatim Provenance:** Generative cloud tools frequently hallucinate paraphrases or strip away exact document and character positions, making it difficult to audit or defend findings.

## 1.3 Project Objective
The objective of the **Qualitative Data Analysis Tool (QDAT)** is to provide WSU DGSS researchers with an **offline-first, privacy-preserving qualitative analysis workspace** modeled on NVivo. QDAT runs entirely on the researcher's local machine—combining local sentence parsing, local dense vector embeddings (`all-MiniLM-L6-v2`), semantic similarity search, hierarchical codebook management, and human-in-the-loop deductive and inductive autocoding—while guaranteeing that every search result, code, and suggestion links back to exact `start_char` and `end_char` coordinates in the source text.

## 1.4 Stakeholders
* **Clients / Sponsors:** Season Hoard & Daniel Mueller (WSU Division of Governmental Studies and Services)
* **Faculty Advisor:** Dr. Parteek Kumar (WSU Voiland College of Engineering and Architecture)
* **Development Team (Team SEB):** Bitna White, Evan Bay, Surakanti Srishanth Reddy