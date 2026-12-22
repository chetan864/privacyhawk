"""Lego test: new readers, detectors, checks, country packs and writers snap on without editing PrivacyHawk."""
import ast
import datetime as dt
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from privacyhawk import config, registry, report, scanner
from privacyhawk.model import Table
from privacyhawk.packs import PackError

SRC = Path(__file__).resolve().parents[1] / "src" / "privacyhawk"
AS_OF = dt.date(2026, 12, 22)


def _cpf_ok(s):
    d = [int(c) for c in s if c.isdigit()]
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        r = sum(v * w for v, w in zip(d[:n], range(n + 1, 1, -1))) * 10 % 11 % 10
        if r != d[n]:
            return False
    return True


class MemoryReader:
    """A made-up reader for mem://name targets, standing in for any new source (S3, an ERP, an API)."""
    name = "memory"
    priority = 5

    def __init__(self, data):
        self.data = data

    def can_open(self, target):
        return target.startswith("mem://")

    def open(self, target, open_any):
        rows = self.data[target[len("mem://"):]]
        cols = list(rows[0])
        return [Table(target, "", cols, lambda limit: iter([tuple(r[c] for c in cols) for r in rows][:limit]))]


BR_PACK = {
    "id": "br", "scope": "global", "law": "Brazil: LGPD",
    "detectors": ["email", "cpf"], "hints": ["person_name", "mother_name"],
    "new_detectors": [{"id": "cpf", "label": "Brazil CPF", "sensitivity": "high",
                       "pattern": r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)", "check": "cpf", "keep_last": 2}],
    "new_hints": [{"id": "mother_name", "label": "Mother's name", "sensitivity": "medium",
                   "words": ["nome_mae", "mother"]}],
    "retention_note": "Eliminate data once its purpose ends (LGPD art. 16).",
}

DATA = {"clientes": [{"nome": "Ana", "nome_mae": "Rita", "cpf": "111.444.777-35", "email": "ana@example.com"},
                     {"nome": "Bia", "nome_mae": "Leia", "cpf": "529.982.247-25", "email": "bia@example.com"}]}


def test_new_reader_and_pack_need_no_core_change(tmp_path):
    reg = registry.build(entry_points=False)
    reg.add_reader(MemoryReader(DATA), origin="test")
    reg.add_check("cpf", _cpf_ok, origin="test")
    packs = tmp_path / "packs"
    packs.mkdir()
    (packs / "br.json").write_text(json.dumps(BR_PACK), encoding="utf-8")
    reg.load_pack_dir(packs)
    s = config.Settings(region="global", global_packs=("br",))
    r = scanner.scan(reg.open("mem://clientes"), s, reg, AS_OF)
    got = {(f.column, f.kind, f.scope) for f in r.findings}
    assert ("cpf", "cpf", "Global") in got and ("nome_mae", "mother_name", "Global") in got
    assert ("email", "email", "Global") in got
    text = json.dumps([f.examples for f in r.findings])
    assert "111.444.777-35" not in text and "XXX.XXX.XXX-35" in text
    # and the switch still works with the new pack next to India
    s2 = config.Settings(region="both", global_packs=("br",))
    r2 = scanner.scan(reg.open("mem://clientes"), s2, reg, AS_OF)
    assert any(f.kind == "email" and f.scope == "Both" for f in r2.findings)


def test_custom_writer(tmp_path):
    class TxtWriter:
        name = "txt"

        def write(self, result, out_dir):
            p = Path(out_dir) / "summary.txt"
            p.write_text(f"{len(result.findings)} findings", encoding="utf-8")
            return p

    reg = registry.build(entry_points=False)
    reg.add_reader(MemoryReader(DATA))
    reg.add_writer(TxtWriter())
    r = scanner.scan(reg.open("mem://clientes"), config.Settings(), reg, AS_OF)
    files = report.write_all(r, tmp_path, reg)
    assert files["txt"].read_text() .endswith("findings") and "html" in files


def test_entry_point_plugin_from_an_installed_package(tmp_path):
    # A pip package that PrivacyHawk has never heard of: one module and one entry point.
    site = tmp_path / "site"
    (site / "ph_demo_plugin").mkdir(parents=True)
    (site / "ph_demo_plugin" / "__init__.py").write_text(textwrap.dedent('''
        from privacyhawk.model import Table

        class ErpReader:
            name = "erp"
            priority = 5
            def can_open(self, t): return t.startswith("erp://")
            def open(self, t, open_any):
                rows = [("ABCPK1234Z", "x@example.in"), ("BCDPK2345Y", "y@example.in")]
                return [Table("erp://vendors", "", ["pan", "mail"], lambda limit: iter(rows[:limit]))]

        def register(reg):
            reg.add_reader(ErpReader(), origin="ph-demo-plugin")
    '''), encoding="utf-8")
    dist = site / "ph_demo_plugin-0.1.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: ph-demo-plugin\nVersion: 0.1\n", encoding="utf-8")
    (dist / "entry_points.txt").write_text("[privacyhawk.plugins]\nerp = ph_demo_plugin:register\n", encoding="utf-8")
    code = textwrap.dedent(f'''
        import sys, datetime as dt
        sys.path.insert(0, {str(site)!r})
        from privacyhawk import registry, scanner, config
        reg = registry.build()
        assert reg.origins[("reader", "erp")] == "ph-demo-plugin", reg.origins
        r = scanner.scan(reg.open("erp://x"), config.Settings(region="local"), reg, dt.date(2026, 12, 22))
        print(sorted({{f.kind for f in r.findings}}))
    ''')
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env={"PYTHONPATH": str(SRC.parent), "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    assert "'email'" in out.stdout and "'pan'" in out.stdout


def test_broken_plugin_does_not_stop_the_scan(tmp_path, monkeypatch):
    class EP:
        name = "broken"

        def load(self):
            raise ImportError("missing driver")

    monkeypatch.setattr(registry.metadata, "entry_points", lambda group: [EP()])
    reg = registry.build()
    assert any("broken" in w for w in reg.warnings)
    assert "csv" in reg.readers


@pytest.mark.parametrize("bad, why", [
    ({**BR_PACK, "scope": "galactic"}, "scope"),
    ({**BR_PACK, "detectors": ["nope"], "new_detectors": []}, "unknown detectors"),
    ({**BR_PACK, "new_detectors": [{**BR_PACK["new_detectors"][0], "pattern": "("}]}, "does not compile"),
    ({**BR_PACK, "new_detectors": [{**BR_PACK["new_detectors"][0], "pattern": ".*"}]}, "empty text"),
    ({**BR_PACK, "new_detectors": [{**BR_PACK["new_detectors"][0], "check": "magic"}]}, "unknown check"),
    ({**BR_PACK, "extra": 1}, "unknown keys"),
])
def test_bad_packs_are_refused_whole(tmp_path, bad, why):
    reg = registry.build(entry_points=False)
    reg.add_check("cpf", _cpf_ok)
    before = (dict(reg.detectors), dict(reg.packs))
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(PackError, match=why):
        reg.load_pack_dir(tmp_path)
    assert (dict(reg.detectors), dict(reg.packs)) == before  # nothing half-loaded


def test_reader_must_fit_the_interface():
    reg = registry.build(entry_points=False)
    with pytest.raises(TypeError):
        reg.add_reader(object())


def _imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            mods.add((node.module or "").split(".")[0])
    return mods


def test_core_never_imports_a_concrete_block():
    # The scanner, config and report runner know only the model, settings and interfaces.
    for core in ("scanner.py", "report.py", "config.py"):
        assert not _imports(SRC / core) & {"readers", "writers", "sources"}, core
    # Writers depend on the shared model only, never on the scanner; readers never on scanner or writers.
    for p in (SRC / "writers").glob("*.py"):
        assert _imports(p) <= {"model", "data_writers", "html_writer", "insight", "theme", ""}, p.name
    for p in (SRC / "readers").glob("*.py"):
        assert not _imports(p) & {"scanner", "writers", "report", "config", "registry"}, p.name
    # The model depends on nothing else in PrivacyHawk.
    assert _imports(SRC / "model.py") == set()
