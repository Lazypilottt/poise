"""Runs the real MediaPipe pose model on a photo.

The geometry tests in test_analysis.py use hand-made landmarks, so they pass
even when MediaPipe is missing or broken. These tests run the model end to
end; they are skipped only when MediaPipe is not installed.
"""

import importlib.util
import tempfile
from pathlib import Path
from unittest import skipUnless

from django.test import SimpleTestCase

from coach.analysis.posture import analyse_posture

# In this portrait the head and shoulders lean about 10 degrees clockwise.
PHOTO = Path(__file__).parent / "fixtures" / "astronaut.jpg"


def analyse_rotated(degrees: float, snapshot: bool = False):
    """Rotate the photo counterclockwise by ``degrees`` and analyse it."""
    import cv2

    image = cv2.imread(str(PHOTO))
    height, width = image.shape[:2]
    rotation = cv2.getRotationMatrix2D((width / 2, height / 2), degrees, 1.0)
    rotated = cv2.warpAffine(image, rotation, (width, height), borderMode=cv2.BORDER_REPLICATE)
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.jpg"
        cv2.imwrite(str(frame), rotated)
        snapshot_path = Path(tmp) / "snapshot.jpg" if snapshot else None
        report = analyse_posture([frame], snapshot_path=snapshot_path)
        snapshot_written = snapshot_path is not None and snapshot_path.exists()
    return report, snapshot_written


@skipUnless(importlib.util.find_spec("mediapipe"), "MediaPipe is not installed")
class PoseModelTests(SimpleTestCase):
    def test_level_pose_has_good_posture(self):
        report, snapshot_written = analyse_rotated(10, snapshot=True)  # cancels the lean
        self.assertEqual(report.frames_with_person, 1)
        self.assertEqual(report.good_ratio, 1.0, report.issue_ratios)
        self.assertTrue(snapshot_written)

    def test_strong_lean_is_flagged(self):
        report, _ = analyse_rotated(-20)  # adds to the lean: about 30 degrees
        self.assertEqual(report.frames_with_person, 1)
        self.assertIn("shoulder_tilt", report.issue_ratios)
        self.assertIn("head_tilt", report.issue_ratios)
