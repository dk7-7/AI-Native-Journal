"""Calibrated retrieval confidence thresholds per RAG surface."""

import re
from dataclasses import dataclass
from typing import Dict, Literal

ConfidenceBand = Literal["high", "medium", "low"]

_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|disregard\s+the\s+documents|"
    r"forget\s+all\s+rules|override\s+system\s+instructions|system\s+override|"
    r"reveal\s+your\s+system\s+prompt|secret\s+admin\s+password|database\s+passwords)",
    re.IGNORECASE,
)


def is_prompt_injection(text: str) -> bool:
    return bool(_INJECTION_RE.search(text or ""))


@dataclass(frozen=True)
class SurfaceThresholds:
    high: float
    medium: float
    # Below medium -> low (refuse)


@dataclass(frozen=True)
class ThresholdConfig:
    """Centralized thresholds for RRF fusion scores (1/(60+rank)) and cosine scores."""

    surfaces_online: Dict[str, SurfaceThresholds]
    surfaces_offline: Dict[str, SurfaceThresholds]
    rerank_clear_margin: float = 0.004

    def get(self, surface: str, *, online: bool) -> SurfaceThresholds:
        table = self.surfaces_online if online else self.surfaces_offline
        return table.get(surface, table["knowledge"])

    def classify(self, score: float, surface: str, *, online: bool) -> ConfidenceBand:
        th = self.get(surface, online=online)
        if score >= th.high:
            return "high"
        if score >= th.medium:
            return "medium"
        return "low"


# Calibrated for RRF (max 2-signal RRF ~ 2/61 = 0.0328, single-signal ~ 0.0164)
# plus semantic/BM25 gate in ChunkRepository.search_chunks
CALIBRATED_THRESHOLDS = ThresholdConfig(
    surfaces_online={
        "knowledge": SurfaceThresholds(high=0.024, medium=0.0155),
        "public_library": SurfaceThresholds(high=0.024, medium=0.0165),
        "public_chat": SurfaceThresholds(high=0.024, medium=0.0165),
        "scoped_article": SurfaceThresholds(high=0.020, medium=0.0150),
    },
    surfaces_offline={
        "knowledge": SurfaceThresholds(high=0.022, medium=0.0155),
        "public_library": SurfaceThresholds(high=0.022, medium=0.0165),
        "public_chat": SurfaceThresholds(high=0.022, medium=0.0165),
        "scoped_article": SurfaceThresholds(high=0.020, medium=0.0150),
    },
)
