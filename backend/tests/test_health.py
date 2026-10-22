from alembic.script import ScriptDirectory

from ranktracker.db import MIGRATIONS_DIR


def test_health_reports_ok_with_schema_migrated_to_the_latest_revision(client):
    latest_revision = ScriptDirectory(str(MIGRATIONS_DIR)).get_current_head()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "schema_version": latest_revision}
