import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings

ALICE = {"X-Client-Id": "a" * 32}
BOB = {"X-Client-Id": "b" * 32}
CSV = "age,salary,churn\n" + "".join(f"{20 + i},{1000 * i},{'yes' if i % 2 else 'no'}\n" for i in range(30))


@pytest.fixture
def client(tmp_path, monkeypatch):
    settings = get_settings()
    for name in ("UPLOAD_DIR", "MODELS_DIR", "REPORTS_DIR"):
        monkeypatch.setattr(settings, name, tmp_path)
    monkeypatch.setattr(settings, "DB_PATH", tmp_path / "test.db")

    from app.database.db import init_db
    from app.main import app

    init_db()
    return TestClient(app)


def _upload(client, headers):
    return client.post("/api/datasets/upload", headers=headers, files={"file": ("d.csv", CSV, "text/csv")})


@pytest.fixture
def alice_ids(client):
    dataset_id = _upload(client, ALICE).json()["id"]
    res = client.post("/api/ml/train", headers=ALICE, json={
        "dataset_id": dataset_id, "target": "churn", "feature_columns": ["age", "salary"],
        "problem_type": "classification", "algorithm": "LogisticRegression",
    })
    assert res.status_code == 200, res.text
    # Cleaning creates the working file, which used to be served without any database lookup.
    assert client.post(f"/api/datasets/{dataset_id}/clean", headers=ALICE, json=[]).status_code == 200
    return dataset_id, res.json()["model_id"]


def test_owner_sees_own_data(client, alice_ids):
    dataset_id, model_id = alice_ids
    assert [d["id"] for d in client.get("/api/datasets", headers=ALICE).json()] == [dataset_id]
    assert client.get(f"/api/datasets/{dataset_id}/preview", headers=ALICE).status_code == 200
    assert client.get(f"/api/ml/models/{model_id}", headers=ALICE).status_code == 200


@pytest.mark.parametrize("headers", [BOB, {}, {"X-Client-Id": "short"}])
def test_others_see_nothing(client, alice_ids, headers):
    dataset_id, model_id = alice_ids
    assert client.get("/api/datasets", headers=headers).json() == []
    assert client.get("/api/ml/models", headers=headers).json() == []
    for path in (f"/api/datasets/{dataset_id}", f"/api/datasets/{dataset_id}/preview",
                 f"/api/datasets/{dataset_id}/dashboard", f"/api/ml/problem-type?dataset_id={dataset_id}",
                 f"/api/ml/models/{model_id}", f"/api/ml/models/{model_id}/importance"):
        assert client.get(path, headers=headers).status_code == 404, path
    res = client.post(f"/api/ml/models/{model_id}/predict", headers=headers, json={"input": {}})
    assert res.status_code == 404
    res = client.post("/api/reports/generate", headers=headers, json={"dataset_id": dataset_id})
    assert res.status_code == 404


def test_upload_requires_client_id(client):
    assert _upload(client, {}).status_code == 400
