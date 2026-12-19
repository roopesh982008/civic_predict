"""Lightweight photo verification & severity estimator.

This prototype inspects image metadata/color cues and complaint text heuristics
so citizen uploads receive an instant AI verification & severity estimate.
Drop in a MobileNetV3 / YOLOv8 inference function here for production computer vision.
"""

from pathlib import Path
from typing import Dict, Optional


CATEGORY_KEYWORDS = {
    "pothole": ["pothole", "crack", "road", "asphalt", "crater", "bump", "tar", "damage", "pit"],
    "streetlight": ["light", "lamp", "pole", "dark", "flicker", "bulb", "led", "wire", "street light", "streetlight"],
    "drain": ["drain", "water", "flood", "block", "clog", "sewer", "manhole", "overflow", "stagnant", "gutter"],
}

HIGH_SEVERITY_WORDS = ["huge", "deep", "danger", "accident", "spark", "shock", "overflow", "flood", "collapsed", "broken", "urgent", "severe", "dark", "open manhole"]
LOW_SEVERITY_WORDS = ["small", "minor", "dim", "slow", "tiny", "slight"]


def analyze_report(
    category: str,
    title: str,
    description: str,
    image_path: Optional[Path] = None,
) -> Dict:
    text = f"{title} {description}".lower()

    # Check keyword alignment for category verification
    scores = {cat: sum(1 for kw in kws if kw in text) for cat, kws in CATEGORY_KEYWORDS.items()}
    best_cat = max(scores, key=scores.get)
    if scores[best_cat] == 0:
        verified_category = category
        confidence = 0.72
    else:
        verified_category = best_cat
        confidence = min(0.96, 0.70 + scores[best_cat] * 0.08)

    # Severity heuristic (1.0 - 5.0)
    severity = 3.0
    for w in HIGH_SEVERITY_WORDS:
        if w in text:
            severity += 0.6
    for w in LOW_SEVERITY_WORDS:
        if w in text:
            severity -= 0.5

    # Inspect photo contrast/darkness slightly if PIL is available
    image_inspected = False
    if image_path and image_path.exists():
        try:
            from PIL import Image
            import numpy as np

            with Image.open(image_path) as img:
                thumb = img.convert("RGB").resize((64, 64))
                arr = np.asarray(thumb, dtype=np.float32)
                brightness = float(arr.mean())
                if category == "streetlight" and brightness < 75:
                    severity += 0.4
                    confidence = min(0.97, confidence + 0.06)
                elif category == "pothole" and arr.std() > 52:
                    confidence = min(0.97, confidence + 0.05)
                image_inspected = True
        except Exception:
            pass

    severity = round(max(1.0, min(5.0, severity)), 1)
    return {
        "verified_category": verified_category,
        "confidence": round(confidence, 2),
        "suggested_severity": severity,
        "image_inspected": image_inspected,
        "model": "heuristic-cv-bridge-v1 (ready for MobileNet/YOLO)",
    }
