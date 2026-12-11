import os
import tempfile

# Must be set before app.database is imported.
_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db}"
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("ALERT_ON_READING", "false")   # tests start checks by hand
