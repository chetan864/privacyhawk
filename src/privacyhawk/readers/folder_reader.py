import os
from pathlib import Path

from ..model import Table


class FolderReader:
    """Walks a folder and hands every file to whichever reader can open it, including plug-in readers."""
    name = "folder"
    priority = 30

    def can_open(self, target: str) -> bool:
        return "://" not in target and Path(target).is_dir()

    def open(self, target: str, open_any) -> list[Table]:
        root = Path(target)
        out: list[Table] = []
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                fp = Path(dirpath) / fn
                tables = open_any(str(fp), quiet=True)
                rel = str(fp.relative_to(root))
                for t in tables:
                    t.source = rel
                out.extend(tables)
        return out
