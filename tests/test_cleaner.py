"""Everything here runs inside a temporary folder, never in real folders."""
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from mcc.core import ui
from mcc.modules import cleaner
from mcc.modules.cleaner import logic


@pytest.fixture
def dl(tmp_path):
    for n in ("a.pdf", "b.JPEG", "c.mp4", "d.exe", "e.xyz", "half.crdownload", "link.lnk", "f.pptx"):
        (tmp_path / n).write_text(n)
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Documents" / "a.pdf").write_text("older file")
    (tmp_path / "my project").mkdir()
    (tmp_path / "my project" / "x.txt").write_text("x")
    return tmp_path


def test_sort_never_overwrites_and_undo_restores(db, dl):
    logic.setup(db)
    before = {str(p): p.read_text() for p in dl.rglob("*") if p.is_file()}
    plan = logic.plan_sort(dl)
    assert {s.name for s, _ in plan} == {"a.pdf", "b.JPEG", "c.mp4", "d.exe", "e.xyz", "f.pptx"}
    assert logic.run_sort(db, plan) == (6, [])
    assert (dl / "Documents" / "a.pdf").read_text() == "older file"
    assert (dl / "Documents" / "a (2).pdf").read_text() == "a.pdf"
    assert (dl / "Images" / "b.JPEG").exists() and (dl / "Other" / "e.xyz").exists()
    assert (dl / "half.crdownload").exists() and (dl / "my project" / "x.txt").exists()
    assert logic.undo_sort(db) == (6, [])
    assert {str(p): p.read_text() for p in dl.rglob("*") if p.is_file()} == before
    assert not (dl / "Images").exists()
    assert logic.undo_sort(db)[1] == ["Nothing to undo."]


def test_new_files_are_left_for_auto_sort(dl):
    assert logic.plan_sort(dl, min_age=300) == []


def test_file_in_use_is_reported(db, dl):
    logic.setup(db)
    import ctypes
    h = ctypes.windll.kernel32.CreateFileW(str(dl / "a.pdf"), 0x80000000, 0, None, 3, 0, None)
    moved, problems = logic.run_sort(db, logic.plan_sort(dl))
    ctypes.windll.kernel32.CloseHandle(h)
    assert moved == 5 and "a.pdf" in problems[0]


def test_duplicates_and_large(tmp_path):
    data = os.urandom(200 * 1024)
    (tmp_path / "one.bin").write_bytes(data)
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "two.bin").write_bytes(data)
    (tmp_path / "near.bin").write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    os.link(tmp_path / "one.bin", tmp_path / "hard.bin")
    groups = logic.duplicates(tmp_path)
    assert len(groups) == 1 and len(groups[0][1]) == 2
    assert not logic.keeps_one(groups, groups[0][1])
    assert logic.keeps_one(groups, groups[0][1][:1])
    assert logic.large_files(tmp_path, min_mb=0.1)[0][1] == 200 * 1024
    assert logic.large_files(tmp_path) == []
    assert logic.duplicates(tmp_path, stop=lambda: True) == []


def test_recycle_refuses_drives_without_bin(monkeypatch, tmp_path):
    f = tmp_path / "keep.txt"
    f.write_text("x")
    monkeypatch.setattr(logic, "has_recycle_bin", lambda p: False)
    done, problems = logic.recycle([str(f)])
    assert done == [] and problems and f.exists()


def test_page_needs_confirmation(make_page, monkeypatch, tmp_path):
    data = os.urandom(150 * 1024)
    for n in ("a.bin", "b.bin"):
        (tmp_path / n).write_bytes(data)
    monkeypatch.setattr(cleaner, "downloads_dir", lambda: tmp_path)
    p = make_page(cleaner.CleanerPage)
    p.where.addItem("t", str(tmp_path))
    p.where.setCurrentIndex(p.where.count() - 1)
    p.scan("dup")
    for _ in range(100):
        if not p.thread_:
            break
        QTest.qWait(30)
    top = p.tree.topLevelItem(0)
    assert top.childCount() == 2
    called = []
    monkeypatch.setattr(logic, "recycle", lambda paths: (called.append(paths) or (paths, [])))
    monkeypatch.setattr(ui, "tell", lambda *a: called.append("told"))
    for i in range(2):
        top.child(i).setCheckState(0, Qt.Checked)
    p.delete()
    assert called == ["told"]                            # all copies: refused
    top.child(0).setCheckState(0, Qt.Unchecked)
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: False)
    p.delete()
    p.sort()
    assert called == ["told"] and (tmp_path / "a.bin").exists()   # said no: nothing happens
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    p.delete()
    assert len(called) == 2 and top.childCount() == 1


def test_auto_sort_is_off_by_default(make_page, monkeypatch, dl):
    monkeypatch.setattr(cleaner, "downloads_dir", lambda: dl)
    p = make_page(cleaner.CleanerPage)
    p.auto_sort()
    assert (dl / "a.pdf").exists()
