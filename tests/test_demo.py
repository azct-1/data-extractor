"""
Tests for the web demo (demo/streamlit_app.py).

They use Streamlit's built-in AppTest, which runs the page without a browser.
Streamlit needs Python 3.11+, so these tests are skipped where it isn't installed
(the core tool still supports Python 3.10).
"""

import importlib.util
import os

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "demo", "streamlit_app.py")


def load_demo_module():
    """Import the demo file as a module (its main() only runs under Streamlit)."""
    spec = importlib.util.spec_from_file_location("streamlit_app", APP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_app():
    app = st_testing.AppTest.from_file(APP, default_timeout=30)
    app.run()
    assert not app.exception, app.exception
    return app


def metrics(app):
    return {m.label: int(m.value) for m in app.metric}


def test_page_shows_how_to_use_text():
    app = run_app()
    assert any("How to use this demo" in info.value for info in app.info)


def test_word_sample_gives_the_documented_result():
    app = run_app()
    app.button[0].click().run()
    assert metrics(app) == {"ADD": 2, "REMOVE": 2, "UPDATE": 1}
    assert "X1042-AB" in " ".join(block.value for block in app.code)


def test_pdf_sample_gives_the_documented_result():
    app = run_app()
    app.selectbox[0].select_index(1).run()
    app.button[0].click().run()
    assert metrics(app) == {"ADD": 2, "REMOVE": 1, "UPDATE": 1}


class FakeUpload:
    """Stands in for Streamlit's UploadedFile: a name and the file's bytes."""

    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


def test_upload_is_read_and_its_temp_folder_deleted(monkeypatch):
    demo = load_demo_module()
    seen = {}
    real_run = demo.run_extract

    def spy(path):
        seen["path"] = path
        return real_run(path)

    monkeypatch.setattr(demo, "run_extract", spy)
    with open(os.path.join(ROOT, "samples", "checkbox_form.docx"), "rb") as handle:
        groups, _ = demo.extract_upload(FakeUpload("../../evil name.docx", handle.read()))
    assert groups["ADD"] == ["4821-QX", "7710-AB"]
    assert os.path.basename(seen["path"]) == "upload.docx", "visitor file names are never used as paths"
    assert not os.path.exists(os.path.dirname(seen["path"])), "the temporary folder must be deleted"


def test_upload_of_wrong_type_is_refused():
    demo = load_demo_module()
    with pytest.raises(demo.UnsupportedFileError):
        demo.extract_upload(FakeUpload("notes.txt", b"hello"))


def test_fake_word_upload_gives_a_clear_error_not_a_crash():
    demo = load_demo_module()
    with pytest.raises(demo.UnreadableDocumentError):
        demo.extract_upload(FakeUpload("fake.docx", b"this is not a zip file"))


def test_upload_limit_is_set():
    with open(os.path.join(ROOT, ".streamlit", "config.toml"), encoding="utf-8") as handle:
        assert "maxUploadSize = 5" in handle.read()
