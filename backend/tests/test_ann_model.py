from pathlib import Path
import numpy as np

from backend.app.database.data_loader import DataLoader
from backend.app.services.ann_predictor import (
    FEATURE_NAMES,
    TimetableANNPredictor,
    extract_schedule_features,
)
from backend.app.services.baseline_scheduler import BaselineScheduler


def test_extract_schedule_features_shape():
    ds = DataLoader().load_dataset()
    res = BaselineScheduler(ds).schedule()
    feats = extract_schedule_features(res.assignments, ds)
    assert feats.shape == (len(FEATURE_NAMES),)
    assert feats[0] == float(len(res.assignments))
    assert not np.isnan(feats).any()


def test_ann_predictor_fit_predict_and_save_load(tmp_path: Path):
    rng = np.random.default_rng(42)
    X = rng.normal(0.0, 1.0, size=(60, len(FEATURE_NAMES)))
    y = np.clip(500.0 + 120.0 * X[:, 0] - 80.0 * X[:, 1], 0.0, 1000.0)

    model = TimetableANNPredictor(lr=0.02, seed=42)
    losses = model.fit(X, y, epochs=120, batch_size=16)
    assert len(losses) == 120
    assert losses[-1] < losses[0]

    preds = model.predict(X[:5])
    assert preds.shape == (5,)
    assert np.all((preds >= 0.0) & (preds <= 1000.0))

    model_file = tmp_path / "ann.npz"
    model.save(model_file)
    loaded = TimetableANNPredictor.load(model_file)
    np.testing.assert_allclose(loaded.predict(X[:5]), preds, atol=1e-6)


def test_pretrained_ann_model_loads_and_api_predicts():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    root_dir = Path(__file__).resolve().parent.parent.parent
    npz_path = root_dir / "results" / "models" / "timetable_ann_model.npz"
    json_path = root_dir / "results" / "models" / "timetable_ann_model.json"
    assert npz_path.exists(), "Pretrained ANN weights missing"
    assert json_path.exists(), "Pretrained ANN metadata missing"

    model = TimetableANNPredictor.load(npz_path)
    ds = DataLoader(dataset_name="small").load_dataset()
    sched = BaselineScheduler(ds).schedule()
    feats = extract_schedule_features(sched.assignments, ds)
    pred = float(model.predict(feats)[0])
    assert 0.0 <= pred <= 1000.0

    client = TestClient(app)
    resp = client.get("/api/analytics/ann-prediction?dataset=small")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["model_loaded"] is True
    assert 0.0 <= payload["predicted_fitness"] <= 1000.0
    assert 0.0 <= payload["actual_fitness"] <= 1000.0
    assert len(payload["features"]) == len(FEATURE_NAMES)
