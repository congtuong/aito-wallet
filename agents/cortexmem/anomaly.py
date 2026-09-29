"""AnomalyDetector — flag unusual behavior patterns via z-score."""

import math
from typing import Any

import numpy as np


class AnomalyDetector:
    """Detect outliers in procedural fingerprints."""

    TAU = 1.5
    EPS = 1e-8

    @classmethod
    def compute_zscores(cls, vectors: list[list[float]]) -> list[float]:
        """Compute z-score for each vector against the population mean."""
        if not vectors or len(vectors) < 2:
            return [0.0] * len(vectors)

        X = np.array(vectors, dtype=np.float32)
        mu = np.mean(X, axis=0)
        sigma = np.std(X, axis=0) + cls.EPS
        z = (X - mu) / sigma
        # Aggregate z-scores per vector (mean absolute z)
        return [float(np.mean(np.abs(row))) for row in z]

    @classmethod
    def flag_outliers(
        cls,
        docs: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Flag documents whose behavior vector is anomalous.

        Returns list of docs augmented with `_anomaly_score` and `_is_outlier`.
        """
        vectors = []
        valid_indices = []
        for i, doc in enumerate(docs):
            emb = doc.get("embedding")
            if emb and len(emb) > 0:
                vectors.append(emb)
                valid_indices.append(i)

        if len(vectors) < 2:
            return docs

        zscores = cls.compute_zscores(vectors)
        mean_z = sum(zscores) / len(zscores)
        std_z = math.sqrt(sum((z - mean_z) ** 2 for z in zscores) / len(zscores)) + cls.EPS

        for idx, z in zip(valid_indices, zscores):
            docs[idx]["_anomaly_score"] = z
            docs[idx]["_is_outlier"] = z > mean_z + cls.TAU * std_z

        return docs
