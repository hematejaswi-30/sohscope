"""SoHScope ML core package: dataset ingestion, feature contracts, training, and inference."""

from sohscope.ml.datasets import load_nasa_pcoe, load_oxford, load_unified_dataset
from sohscope.ml.features import FEATURE_BOUNDS, FEATURE_COLUMNS, FEATURE_METADATA
from sohscope.ml.inference import (
    ensure_bundle_loaded,
    is_bundle_loaded,
    predict_soh,
    reload_bundle,
)

__all__ = [
    "FEATURE_BOUNDS",
    "FEATURE_COLUMNS",
    "FEATURE_METADATA",
    "ensure_bundle_loaded",
    "is_bundle_loaded",
    "load_nasa_pcoe",
    "load_oxford",
    "load_unified_dataset",
    "predict_soh",
    "reload_bundle",
]
