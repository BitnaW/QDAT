# QDAT Frontend

The React frontend for QDAT. Its layout is modeled on NVivo, the tool our clients already know, in a slimmer form.

## Pages

* **Project home** with counts of documents and codes
* **Documents** to import files (button or drag and drop), read a key-sentence summary and the full text, and code by highlighting text
* **Codes** to manage, merge, and split codes and see every passage coded with each one
* **Autocode** to suggest passages for existing codes and to discover themes
* **Notes** for memos about the project, a document, or a code
* **Queries** for semantic search with similarity sliders, removing results, and coding of results
* **Visualizations** for the code-by-document matrix, with CSV export
* **Reports** for a project summary, with CSV export and printing

**New** and **Open** project dialogs switch between saved projects. Undo is Ctrl+Z and redo is Ctrl+Y or Ctrl+Shift+Z (Cmd on macOS).

All of these pages use the real backend. The **Sentiment** item in the sidebar is a placeholder and does nothing yet.

## Running locally

Start the backend first (see `code/backend/README.md`), then in a second terminal. From the repository root on macOS or Linux

```bash
cd code/frontend
npm install
npm run dev
```

On Windows PowerShell

```powershell
cd code\frontend
npm.cmd install
npm.cmd run dev
```

Open the local URL printed by Vite, usually <http://localhost:5173>.

The frontend talks to <http://localhost:8000> unless the `VITE_API_URL` environment variable says otherwise. The backend only accepts requests from ports 5173 and 3000, so if Vite starts on another port, free up 5173 and restart it.

To create a production build

```bash
cd code/frontend
npm run build
```

On Windows PowerShell, use `npm.cmd run build`.

## Built with

React, React Router, Vite, and Tailwind CSS.