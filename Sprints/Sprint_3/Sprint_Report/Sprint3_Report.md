# Sprint 3 Report (November 9 to December 5, 2026)

## YouTube link of Sprint 3 Video (Make this video unlisted)

There is no separate Sprint 3 video. As the assignment instructions say, Sprint 3 is evaluated through Section 5 (Sprint 3 Achievements) of our Final Presentation video, which is submitted with the Final Demo assignment.

## What's New (User Facing)
 * A working codebook. Researchers can create, rename, recolor, nest, and delete codes, and each code shows how many passages are coded with it and how many suggestions are waiting for review.
 * Manual coding. A researcher can code any passage found by search with a code from the codebook. Accepted passages are highlighted in the document reader in the color of their code.
 * Autocoding from the codebook. QDAT matches stored sentences to each existing code and saves the best matches as suggestions. Nothing is applied until the researcher accepts it, and suggestions can be accepted or rejected one at a time or in bulk. A rejected passage is not suggested again.
 * Theme discovery. QDAT groups sentences with similar meaning into candidate themes, labels each with keywords, and shows example sentences. Accepting a theme creates a new code, marked as AI generated, with the theme's sentences as suggestions.
 * Jump to location. Clicking a search result, a code reference, or a suggestion opens the source document at that passage and highlights it.
 * Search controls. A minimum similarity slider and a maximum results slider let researchers decide how loose or strict a search is.
 * A new Autocode page in the side navigation, and a count of pending suggestions so reviewers know what is waiting.

## Work Summary (Developer Facing)
After the clients' November 3 demo feedback, we agreed that coding was the next priority, because search alone did not yet let a researcher do the core job of tagging and organizing passages. We built the work in layers so it could be tested without the real model. First came a codebook and annotation store with its own API, where a manual code, an AI suggestion, and an accepted suggestion are all the same kind of record that differ only by status. Autocoding was then built on top of that and reuses the sentence vectors saved at upload time, so nothing is embedded twice. Deductive autocoding builds a prototype vector for each code from its definition and accepted examples and ranks sentences against it, and theme discovery clusters stored vectors and describes each cluster with TF-IDF keywords, so running it twice gives the same themes. We wrote 64 automated tests that use a small fake embedding model, so the whole suite runs in about a second without downloading anything. On the frontend we replaced the sample Codebook data with live data and added the Autocode page and the jump to passage behavior. The biggest barriers were process problems. Autocoding lived on its own feature branch while other work continued on main, so merging happened late in the sprint, and database persistence, which several features depend on, did not get finished. Our biggest lessons from the semester were to agree on shared data shapes early, to merge branches often, and to keep documentation in step with the code. Parts of the code were written with the help of an AI coding assistant, which is visible in the repository history. We ran the full test suite and checked the behavior in the application, and the team remains responsible for everything we submit.

## Unfinished Work
Several items were not finished by the end of this sprint. All data, including documents, codes, and annotations, is still kept in memory and is lost when the backend restarts. The PostgreSQL and pgvector layer is planned, and the code and field names were written to match the planned tables, but the database itself is not built, so the work moves to CptS 423. Researchers also cannot yet create a code by selecting text directly in the document reader, only from search results. Document summaries, removing individual results from a search, and cleaning page headers and other irrelevant text out of parsed documents were not started. We have only the MiniLM embedding model available, so the comparison of other models that the clients asked for did not happen. New project creation and deployment with automated builds were also not done. The main items are tracked as open issues 21 and 40 through 44, and the rest will be picked up in CptS 423.

## Completed Issues/User Stories
Here are links to the issues that we completed in this sprint:

 * https://github.com/BitnaW/QDAT/issues/22 Autocoding 1 of 7, backend codebook and annotation store with a CRUD API
 * https://github.com/BitnaW/QDAT/issues/23 Autocoding 2 of 7, backend suggestions from the codebook (deductive autocoding)
 * https://github.com/BitnaW/QDAT/issues/24 Autocoding 3 of 7, backend theme discovery by clustering sentences (inductive autocoding)
 * https://github.com/BitnaW/QDAT/issues/25 Autocoding 4 of 7, frontend codebook with list, create, edit, and delete
 * https://github.com/BitnaW/QDAT/issues/26 Autocoding 5 of 7, frontend codes in the document reader and jump to a passage
 * https://github.com/BitnaW/QDAT/issues/27 Autocoding 6 of 7, frontend Autocode page, Suggest from codebook
 * https://github.com/BitnaW/QDAT/issues/28 Autocoding 7 of 7, frontend Autocode page, Discover themes
 * https://github.com/BitnaW/QDAT/issues/19 Connect the frontend to the backend

## Incomplete Issues/User Stories
Here are links to issues we worked on but did not complete in this sprint:

 * https://github.com/BitnaW/QDAT/issues/21 Database persistence took longer than expected and other features were prioritized, so it moves to CptS 423.
 * https://github.com/BitnaW/QDAT/issues/40 Coding by selecting text in the reader was not reached because autocoding and the Codebook took the time.
 * https://github.com/BitnaW/QDAT/issues/41 Document summaries were deferred behind coding work.
 * https://github.com/BitnaW/QDAT/issues/42 Cleaning headers and irrelevant text out of parsed documents was deferred.
 * https://github.com/BitnaW/QDAT/issues/43 Comparing other embedding models was deferred.
 * https://github.com/BitnaW/QDAT/issues/44 Deployment and automated builds were deferred.

## Team Contributions
 * Evan Bay built the coding and autocoding work in issues 22 through 28, which covers the codebook and annotation store and API, both autocoding methods, and the frontend Codebook, document reader, and Autocode pages.
 * Bitna White merged the feature branches into main so the sprint's work came together in one place, revised and resubmitted the CptS 421 project report, and manages the GitHub repository and the Kanban board.
 * Srishanth Reddy Surakanti wrote the Sprint 3 documentation, which is the README files, the system architecture and data model documents, the test strategy, and this report.

## Code Files for Review
Please review the following code files, which were actively developed during this sprint, for quality:
 * [code/backend/app/coding/store.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/coding/store.py)
 * [code/backend/app/coding/api.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/coding/api.py)
 * [code/backend/app/autocoding/deductive.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/autocoding/deductive.py)
 * [code/backend/app/autocoding/inductive.py](https://github.com/BitnaW/QDAT/blob/main/code/backend/app/autocoding/inductive.py)
 * [code/frontend/src/search/SearchPage.jsx](https://github.com/BitnaW/QDAT/blob/main/code/frontend/src/search/SearchPage.jsx)
 * [code/frontend/src/autocode/ThemesTab.jsx](https://github.com/BitnaW/QDAT/blob/main/code/frontend/src/autocode/ThemesTab.jsx)

## Retrospective Summary
Here's what went well:
  * Client feedback from the November 3 demo gave us a clear order of work.
  * Building the coding layer first meant autocoding could reuse it, and manual and AI coding share one data model.
  * 64 automated tests that run in about a second made it safe to change code late in the sprint.
  * Suggestions always wait for the researcher to accept them, which fits the clients' wish to stay in control of their analysis.

Here's what we'd like to improve:
  * Merge branches weekly instead of at the end of a sprint.
  * Update the Kanban board and issue checklists as work happens so the board matches the code.
  * Keep the README and design documents in step with the code. Our documentation described a database that did not exist yet.
  * Start the persistence layer earlier, since many features depend on it.

Here are changes we plan to implement next semester in CptS 423:
  * Build the PostgreSQL and pgvector persistence layer so projects survive a restart.
  * Add coding by selecting text in the reader, document summaries, and removing results from a search.
  * Clean headers and irrelevant text out of parsed documents.
  * Compare other embedding models and prepare the application for deployment.
