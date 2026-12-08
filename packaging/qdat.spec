# PyInstaller recipe for the Windows build. Run it through build.bat, which
# first builds the frontend into build\frontend and downloads the embedding
# model into build\hf.
# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

HERE = Path(SPECPATH)
BACKEND = HERE.parent / "code" / "backend"
BUILD = HERE / "build"

for needed in (BUILD / "frontend" / "index.html", BUILD / "hf"):
    if not needed.exists():
        raise SystemExit(f"{needed} is missing. Run build.bat, which creates it.")

hiddenimports = (
    collect_submodules("app")
    + collect_submodules("uvicorn")
    + ["multipart", "python_multipart", "sklearn.cluster", "sklearn.metrics.pairwise"]
)

datas = [
    (str(BUILD / "frontend"), "frontend"),
    (str(BUILD / "hf"), "hf"),
]
# Data files some of these libraries read at startup.
for package in ("sentence_transformers", "transformers", "kernels", "huggingface_hub", "tokenizers", "pysbd"):
    try:
        datas += collect_data_files(package)
    except Exception:
        pass
# transformers checks the installed versions of these packages when it starts.
for package in ("transformers", "tokenizers", "huggingface-hub", "safetensors", "tqdm", "regex", "requests",
                "packaging", "filelock", "numpy", "pyyaml", "sentence-transformers", "torch", "scikit-learn",
                "kernels", "accelerate"):
    try:
        datas += copy_metadata(package)
    except Exception:
        pass

a = Analysis(
    [str(HERE / "qdat_launcher.py")],
    pathex=[str(BACKEND)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pytest", "tkinter", "matplotlib", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="QDAT",
    console=True,  # the window shows where data is saved; closing it quits QDAT
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="QDAT", upx=False)
