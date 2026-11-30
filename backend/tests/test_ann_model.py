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
