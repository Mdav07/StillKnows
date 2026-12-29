import pytest
from fastapi.testclient import TestClient

from stillknows.server.app import create_app
from stillknows.server.settings import Settings
from tests.server.helpers import Clock, Student, default_content, write_content


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def make(tmp_path, clock):
    """Build a client; keyword arguments override settings."""
    def _make(skills=None, questions=None, transport=None, **overrides):
        d_skills, d_questions = default_content()
        write_content(tmp_path / "content", skills or d_skills, questions or d_questions)
        settings = Settings(db_path=tmp_path / "t.db", content_dir=tmp_path / "content",
                            relatedness_path=tmp_path / "relatedness.json",
                            web_dir=tmp_path / "web")
        for key, value in overrides.items():
            setattr(settings, key, value)
        return TestClient(create_app(settings, clock=clock, llm_transport=transport))
    return _make


@pytest.fixture
def client(make):
    return make()


@pytest.fixture
def student(client):
    return Student(client)


@pytest.fixture
def only(make):
    """A student whose content has just the named skills."""
    def _only(*names, **overrides):
        skills, questions = default_content()
        return Student(make([s for s in skills if s["id"] in names],
                            [q for q in questions if q["skill_id"] in names], **overrides))
    return _only
