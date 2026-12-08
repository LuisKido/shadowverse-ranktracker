"""Seam: one captured frame -> the screen state it shows.

Real frames live in samples/fixtures/frames/<state>/*.png (ignored by Git: game
screenshots stay local). Those tests are skipped when the folder is missing."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.screen import FrameClassifier, ScreenState

FRAMES_DIR = Path(
    os.environ.get("RANKTRACKER_SAMPLE_FRAMES", Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "frames")
)
LABELED_FRAMES = sorted(FRAMES_DIR.glob("*/*.png")) if FRAMES_DIR.is_dir() else []
needs_frames = pytest.mark.skipif(not LABELED_FRAMES, reason=f"no labeled frames in {FRAMES_DIR}")


@pytest.fixture(scope="module")
def classifier() -> FrameClassifier:
    return FrameClassifier()


@needs_frames
@pytest.mark.parametrize("path", LABELED_FRAMES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_real_frames_are_classified_as_labeled(classifier, path):
    frame = cv2.imread(str(path))

    assert classifier.classify(frame) == ScreenState(path.parent.name)


@needs_frames
def test_frames_captured_at_a_smaller_resolution_are_classified_too(classifier):
    path = next(p for p in LABELED_FRAMES if p.parent.name == "opponent_turn")
    frame = cv2.resize(cv2.imread(str(path)), (1280, 720), interpolation=cv2.INTER_AREA)

    assert classifier.classify(frame) == ScreenState.OPPONENT_TURN


@pytest.mark.parametrize("value", [0, 128, 255])
def test_a_flat_frame_is_unknown(classifier, value):
    frame = np.full((1080, 1920, 3), value, dtype=np.uint8)

    assert classifier.classify(frame) == ScreenState.UNKNOWN
