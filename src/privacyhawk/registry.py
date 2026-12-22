"""The one place plug-ins snap on. The scanner, config and CLI ask the registry for readers, detectors,
hints, checks, packs and writers; they never import a concrete one.

Ways to add a block, none of which edits PrivacyHawk itself:
  * a pip package with an entry point in the "privacyhawk.plugins" group, pointing to register(registry)
  * a folder of pack JSON files: --packs-dir, pack_dirs in privacyhawk.toml, or PRIVACYHAWK_PACKS
  * in code: registry.add_reader(...), add_detector(...), add_check(...), add_writer(...), add_pack(...)
"""
from __future__ import annotations

import os
from importlib import metadata
from importlib.resources import files
from pathlib import Path
from typing import Callable

from .model import NameHint, Pack, Reader, Table, Writer

ENTRY_POINT_GROUP = "privacyhawk.plugins"


class NoReader(LookupError):
    pass


class Registry:
    def __init__(self):
        self.readers: dict[str, Reader] = {}
        self.writers: dict[str, Writer] = {}
        self.detectors: dict = {}
        self.hints: dict[str, NameHint] = {}
        self.checks: dict[str, Callable[[str], bool]] = {}
        self.packs: dict[str, Pack] = {}
        self.hooks: dict[str, list] = {}  # event -> [fn(...)]; see add_hook
        self.scan_options: list[Callable] = []   # fn(argparse parser) adds options to `privacyhawk scan`
        self.commands: dict[str, tuple] = {}     # name -> (help, setup(parser), run(args, registry) -> int)
        self.config_sections: dict[str, dict] = {}  # filled from privacyhawk.toml: [section] -> its table
        self.origins: dict[tuple[str, str], str] = {}
        self.warnings: list[str] = []

    # ---- adding blocks ----
    def _note(self, kind, key, origin, existing):
        if key in existing:
            self.warnings.append(f"{kind} {key!r} from {origin} replaces the one from "
                                 f"{self.origins.get((kind, key), 'built in')}")
        self.origins[(kind, key)] = origin

    def add_reader(self, reader: Reader, origin: str = "built in"):
        if not isinstance(reader, Reader):
            raise TypeError(f"{reader!r} is not a reader: it needs name, priority, can_open() and open()")
        self._note("reader", reader.name, origin, self.readers)
        self.readers[reader.name] = reader

    def add_writer(self, writer: Writer, origin: str = "built in"):
        if not isinstance(writer, Writer):
            raise TypeError(f"{writer!r} is not a writer: it needs name and write()")
        self._note("writer", writer.name, origin, self.writers)
        self.writers[writer.name] = writer

    def add_detector(self, det, origin: str | None = None):
        from .model import Detector
        if not isinstance(det, Detector):
            raise TypeError(f"{det!r} is not a detector")
        origin = origin or getattr(det, "origin", "built in")
        self._note("detector", det.id, origin, self.detectors)
        self.detectors[det.id] = det

    def add_hint(self, hint: NameHint, origin: str = "built in"):
        self._note("hint", hint.id, origin, self.hints)
        self.hints[hint.id] = hint

    def add_check(self, name: str, fn: Callable[[str], bool], origin: str = "built in"):
        self._note("check", name, origin, self.checks)
        self.checks[name] = fn

    def add_hook(self, event: str, fn: Callable, origin: str = "built in"):
        """Run fn at an event of `privacyhawk scan`:
          "before_scan" fn(tables, settings, args, registry), after readers open the targets: may set a
                        table's sampler, profiler or meta (big-data plug-ins do).
          "after_scan"  fn(tables, result, settings, args, registry), before reports are written: add to
                        result.extra / result.sections / result.cards.
          "after_write" fn(result, out_dir, files, settings, args, registry), once reports are on disk."""
        self.hooks.setdefault(event, []).append(fn)
        self.origins[("hook", f"{event}:{getattr(fn, '__name__', fn)}")] = origin

    def add_scan_option(self, fn: Callable, origin: str = "built in"):
        self.scan_options.append(fn)

    def add_command(self, name: str, help: str, setup: Callable, run: Callable, origin: str = "built in"):
        self._note("command", name, origin, self.commands)
        self.commands[name] = (help, setup, run)

    def run_hooks(self, event: str, *args) -> list[str]:
        problems = []
        for fn in self.hooks.get(event, []):
            try:
                fn(*args)
            except Exception as e:  # a broken hook must not lose the scan
                problems.append(f"{getattr(fn, '__name__', 'hook')}: {type(e).__name__}: {e}")
        return problems

    def add_pack(self, pack: Pack):
        self._note("pack", pack.id, pack.origin, self.packs)
        self.packs[pack.id] = pack

    def load_pack_dir(self, folder):
        from .packs import load_pack_dir
        return load_pack_dir(Path(folder), self)

    # ---- using blocks ----
    def open(self, target: str, quiet: bool = False) -> list[Table]:
        """Every table behind one target, from the first reader that can open it."""
        for r in sorted(self.readers.values(), key=lambda r: (r.priority, r.name)):
            if r.can_open(target):
                return r.open(target, self.open)
        if quiet:
            return []
        raise NoReader(f"no reader can open {target!r}; installed readers: {', '.join(sorted(self.readers))}")


def _load_builtins(reg: Registry):
    from .detectors import BUILTIN_CHECKS, BUILTIN_DETECTORS, BUILTIN_HINTS
    from .readers import BUILTIN_READERS
    from .writers import BUILTIN_WRITERS
    for name, fn in BUILTIN_CHECKS.items():
        reg.add_check(name, fn)
    for d in BUILTIN_DETECTORS:
        reg.add_detector(d)
    for h in BUILTIN_HINTS:
        reg.add_hint(h)
    for r in BUILTIN_READERS:
        reg.add_reader(r)
    for w in BUILTIN_WRITERS:
        reg.add_writer(w)
    from .packs import load_pack_file
    for f in sorted(files("privacyhawk").joinpath("packdata").iterdir(), key=lambda p: p.name):
        if f.name.endswith(".json"):
            load_pack_file(Path(str(f)), reg)
    # built-in packs are "built in", not a file path
    for p in list(reg.packs.values()):
        reg.packs[p.id] = Pack(**{**p.__dict__, "origin": "built in"})


def _load_entry_points(reg: Registry):
    for ep in metadata.entry_points(group=ENTRY_POINT_GROUP):
        try:
            register = ep.load()
            register(reg)
        except Exception as e:  # a broken plug-in must not stop the scan
            reg.warnings.append(f"plug-in {ep.name!r} could not load: {type(e).__name__}: {e}")


def build(pack_dirs=(), entry_points: bool = True) -> Registry:
    reg = Registry()
    _load_builtins(reg)
    if entry_points:
        _load_entry_points(reg)
    dirs = [d for d in os.environ.get("PRIVACYHAWK_PACKS", "").split(os.pathsep) if d] + list(pack_dirs)
    for d in dirs:
        reg.load_pack_dir(d)
    return reg
