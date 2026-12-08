"""Several projects, each with its own SQLite file.

A project's documents, codes, annotations and undo history live in its own
database file, so projects never mix. A small JSON file, projects.json, next
to the default database lists the projects and remembers which one is open.

The first time this runs, the existing database (data/qdat.db, or the file in
QDAT_DB_PATH) becomes the default project, so no data has to be copied.
"""

import json
import os
import threading
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.db import DEFAULT_DB_PATH, Database

DEFAULT_PROJECT_NAME = "My project"


class UnknownProjectError(LookupError):
    """Raised when a project id does not exist."""


class DuplicateProjectError(ValueError):
    """Raised when another project already has the same name."""


@dataclass
class Project:
    id: str
    name: str
    file: str  # database file, relative to the folder of projects.json when inside it
    created_at: str


class ProjectManager:
    """Lists projects, creates them, and opens their databases.

    A database stays open once a project has been opened, so switching back
    keeps that project's undo history.
    """

    def __init__(self, default_db_path: str | os.PathLike) -> None:
        self._default_db = Path(default_db_path).resolve()
        self._folder = self._default_db.parent
        self._registry = self._folder / "projects.json"
        self._lock = threading.RLock()
        self._open: dict[str, Database] = {}
        # Anything the app keeps per open project (its stores), by project id.
        self.workspaces: dict[str, object] = {}
        self._projects: list[Project] = []
        self._active_id = ""
        self._read()

    @classmethod
    def from_env(cls) -> "ProjectManager":
        """Keep projects next to the file named by QDAT_DB_PATH, or the default file."""
        return cls(os.environ.get("QDAT_DB_PATH") or DEFAULT_DB_PATH)

    # Registry file

    def _read(self) -> None:
        if self._registry.exists():
            data = json.loads(self._registry.read_text(encoding="utf-8"))
            self._projects = [Project(**p) for p in data.get("projects", [])]
            self._active_id = data.get("active_id", "")
        if not self._projects:
            self._projects = [
                Project(_new_id(), DEFAULT_PROJECT_NAME, self._relative(self._default_db), _now())
            ]
        if self._active_id not in {p.id for p in self._projects}:
            self._active_id = self._projects[0].id
        self._write()

    def _write(self) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        data = {"active_id": self._active_id, "projects": [asdict(p) for p in self._projects]}
        temp = self._registry.with_suffix(".json.tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temp.replace(self._registry)  # all at once, so a crash never leaves half a file

    def _relative(self, path: Path) -> str:
        try:
            return path.relative_to(self._folder).as_posix()
        except ValueError:
            return str(path)

    def _path(self, project: Project) -> Path:
        path = Path(project.file)
        return path if path.is_absolute() else self._folder / path

    # Projects

    def list(self) -> list[Project]:
        """Every project, in the order they were created."""
        return list(self._projects)

    @property
    def active(self) -> Project:
        return self.get(self._active_id)

    def get(self, project_id: str) -> Project:
        for project in self._projects:
            if project.id == project_id:
                return project
        raise UnknownProjectError(project_id)

    def create(self, name: str) -> Project:
        """Add an empty project. It is not opened."""
        with self._lock:
            name = self._check_name(name)
            project_id = _new_id()
            project = Project(project_id, name, f"projects/{project_id}.db", _now())
            self._projects.append(project)
            self._write()
            return project

    def rename(self, project_id: str, name: str) -> Project:
        with self._lock:
            project = self.get(project_id)
            project.name = self._check_name(name, ignore_id=project_id)
            self._write()
            return project

    def open(self, project_id: str) -> Database:
        """Make a project the open one and return its database."""
        with self._lock:
            project = self.get(project_id)
            self._active_id = project.id
            self._write()
            return self.database(project.id)

    def database(self, project_id: str) -> Database:
        """The database of a project, opened on first use."""
        with self._lock:
            db = self._open.get(project_id)
            if db is None:
                db = Database(self._path(self.get(project_id)))
                self._open[project_id] = db
            return db

    def close(self) -> None:
        with self._lock:
            for db in self._open.values():
                db.close()
            self._open.clear()

    def _check_name(self, name: str, ignore_id: str | None = None) -> str:
        name = name.strip()
        if not name:
            raise ValueError("Project name is empty")
        folded = name.casefold()
        for other in self._projects:
            if other.id != ignore_id and other.name.casefold() == folded:
                raise DuplicateProjectError(f"A project named {other.name!r} already exists")
        return name


def _new_id() -> str:
    return uuid.uuid4().hex


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
