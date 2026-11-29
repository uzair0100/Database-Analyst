"""Uploaded files are registered again after a restart; nothing else is written down."""
import pytest

from app.sources import registry, saved


@pytest.fixture
def uploads(temp_data, monkeypatch):
    monkeypatch.setattr(saved, "SAVED_FILE", temp_data / "sources.json")
    monkeypatch.setattr(saved, "UPLOAD_DIR", temp_data / "uploads")
    (temp_data / "uploads").mkdir()
    return temp_data / "uploads"


def upload_csv(folder):
    path = folder / "pets.csv"
    path.write_text("name,legs\nRex,4\n", encoding="utf-8")
    source = registry.add_source(str(path), "pets")
    saved.remember(source.name, source.path)
    return source


def test_csv_upload_comes_back_without_a_second_copy(uploads):
    source = upload_csv(uploads)
    assert source.path.endswith("pets.duckdb")
    source.db.dispose()
    registry.SOURCES.clear()  # as after a restart
    saved.register_saved()
    assert list(registry.SOURCES) == ["pets"]
    assert sorted(p.name for p in uploads.glob("*.duckdb")) == ["pets.duckdb"]


def test_files_outside_the_upload_folder_are_not_saved(uploads, temp_data):
    saved.remember("other", str(temp_data / "other.db"))
    saved.remember("server", None)  # a connection string has no file
    assert saved.load() == []


def test_a_missing_file_is_skipped(uploads):
    saved.remember("gone", str(uploads / "gone.db"))
    saved.register_saved()
    assert registry.SOURCES == {}


def test_a_broken_list_is_ignored(uploads):
    saved.SAVED_FILE.write_text("{not json", encoding="utf-8")
    assert saved.load() == []
