import os
from collections import Counter
from pathlib import Path

from ..housekeeping import MARKER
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
        unread: Counter = Counter()
        for dirpath, dirs, files in os.walk(root):
            if MARKER in files:                       # one of PrivacyHawk's own reports
                dirs[:] = []
                continue
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                fp = Path(dirpath) / fn
                rel = str(fp.relative_to(root))
                try:
                    tables = open_any(str(fp), quiet=True)
                except Exception as e:  # noqa: BLE001  one broken file must not hide the others
                    out.append(Table(rel, "", [], lambda limit=None: iter(()), error=f"{type(e).__name__}: {str(e).replace(str(fp), rel)[:300]}"))
                    continue
                if not tables:
                    unread[fp.suffix.lower().lstrip(".") or "no ending"] += 1
                for t in tables:
                    t.source = rel
                out.extend(tables)
        if unread:
            kinds = ", ".join(f"{n} {k}" for k, n in unread.most_common(8))
            out.append(Table(root.name, "", [], lambda limit=None: iter(()),
                             notes=[f"{sum(unread.values())} file(s) here were not read, because PrivacyHawk doesn't read that kind: {kinds}"]))
        return out
