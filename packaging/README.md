# Packaging QDAT for Windows

This folder builds a version of QDAT that the client can install and run without Python, Node.js or an internet connection. Nothing outside this folder is changed, so the normal development setup (`start.bat`, `npm run dev`, `uvicorn`) works as before.

## What the client gets

* **QDAT-Setup-0.1.0.exe**, an installer. It installs for the current Windows user (no administrator rights needed) and adds QDAT to the Start menu, with an optional desktop shortcut.
* Or **QDAT-windows.zip**, the same app as a folder. Unzip it anywhere and double-click `QDAT.exe`.

When QDAT starts, a small window opens and the browser opens QDAT at http://127.0.0.1:8765. Closing that window quits QDAT. Opening QDAT again while it is running just opens the browser again.

The embedding model (all-MiniLM-L6-v2) is included, so QDAT never needs the internet. Projects are saved in `%LOCALAPPDATA%\QDAT` (for example `C:\Users\<name>\AppData\Local\QDAT`). Uninstalling or updating QDAT keeps them. To back up, copy that folder while QDAT is closed.

## Building it

You need, on a Windows computer:

1. **Python 3.12** from https://www.python.org/downloads/ (keep "py launcher" ticked). Other Python versions on the computer are fine; the build uses its own 3.12 environment.
2. **Node.js 18 or newer** from https://nodejs.org.
3. Optional: **Inno Setup 6 or 7** from https://jrsoftware.org/isinfo.php, to make the installer. Without it you still get the zip.

Then double-click `packaging\build.bat` (or run it in a terminal). The first build downloads about 1 GB (PyTorch and the model) and takes 10 to 20 minutes. Later builds are faster.

The results are in `packaging\build`:

* `dist\QDAT\QDAT.exe`: double-click to test the app before handing it over.
* `QDAT-windows.zip`
* `installer\QDAT-Setup-0.1.0.exe` (if Inno Setup is installed)

The installed app is about 1 GB, mostly PyTorch.

## Files

* `build.bat`: the one command that builds everything.
* `qdat_launcher.py`: the app's entry point. It sets the data folder, uses the bundled model, serves the frontend and the API from one address, and opens the browser. It can also be run from source for testing: `python packaging\qdat_launcher.py` after `build.bat` has created `build\frontend` and `build\hf`.
* `vite.packaging.config.mjs`: builds the frontend into `build\frontend` using the normal Vite config, with the API on the same address.
* `qdat.spec`: the PyInstaller recipe.
* `make-installer.bat`: makes only the installer from an existing `build\dist\QDAT`, without rebuilding. It finds Inno Setup in Program Files, your user Programs folder, PATH or the registry. If it is somewhere else, run `set ISCC=<full path to ISCC.exe>` first.
* `installer.iss`: the Inno Setup installer script. Change `AppVersion` there for a new release.

## Troubleshooting

* **Windows SmartScreen says the app is unrecognized.** The app is not code-signed, so Windows warns the first time. Click "More info", then "Run anyway". Signing needs a code-signing certificate.
* **The build stops at step 1.** Install Python 3.12, delete `packaging\.build-venv` and run `build.bat` again.
* **QDAT.exe closes right away.** Run it from a terminal (`packaging\build\dist\QDAT\QDAT.exe`) to read the error.
