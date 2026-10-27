import os
import sys
import pytest

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

@pytest.fixture(scope="session")
def project_root():
    return ROOT_DIR

@pytest.fixture(scope="session")
def comics_dir(project_root):
    return os.path.join(project_root, "comics")

@pytest.fixture(scope="session")
def characters_dir(project_root):
    return os.path.join(project_root, "characters")

@pytest.fixture(scope="session")
def anchors_dir(characters_dir):
    return os.path.join(characters_dir, "anchors")

@pytest.fixture(scope="session")
def db_path(project_root):
    return os.path.join(project_root, "novel_index.db")
