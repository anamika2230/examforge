import os
import tempfile

_d = tempfile.mkdtemp()  # isolate DB + Qdrant from real data; must be set before app imports
os.environ["DATABASE_URL"] = f"sqlite:///{_d}/t.db"
os.environ["QDRANT_PATH"] = f"{_d}/qdrant"
