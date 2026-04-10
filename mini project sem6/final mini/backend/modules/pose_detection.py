"""
pose_detection.py
-----------------
Uses MediaPipe Pose to detect 33 body landmarks from an image.
Returns shoulder width, hip width, torso height, and key coordinate
pairs needed by the try-on engine to warp clothing onto the body.

Usage:
    from modules.pose_detection import PoseDetector
    detector = PoseDetector()
    result = detector.detect(image_bgr)   # numpy array (BGR)
"""

import cv2
import mediapipe as mp
import numpy as np


class PoseDetector:
    """Wrapper around MediaPipe Pose for body landmark extraction."""

    # MediaPipe landmark indices we care about
    _LEFT_SHOULDER  = 11
    _RIGHT_SHOULDER = 12
    _LEFT_HIP       = 23
    _RIGHT_HIP      = 24
    _LEFT_ELBOW     = 13
    _RIGHT_ELBOW    = 14
    _LEFT_KNEE      = 25
    _RIGHT_KNEE     = 26
    _NOSE           = 0

    def __init__(self, static_mode: bool = True, confidence: float = 0.5):
        """
        Args:
            static_mode: True for single images, False for video streams.
            confidence:  Minimum detection confidence (0.0 – 1.0).
        """
        self._mp_pose = mp.solutions.pose
        self._mp_draw = mp.solutions.drawing_utils
        self._pose = self._mp_pose.Pose(
            static_image_mode=static_mode,
            model_complexity=1,
            min_detection_confidence=confidence,
            min_tracking_confidence=confidence,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def detect(self, image_bgr: np.ndarray) -> dict:
        """
        Detect pose landmarks from a BGR image (as returned by cv2.imdecode).

        Returns a dict with:
            success          : bool — whether a person was detected
            landmarks_px     : list of (x, y) tuples in pixel coords
            annotated_image  : BGR image with skeleton drawn on it
            shoulder_left    : (x, y) pixel coords of left shoulder
            shoulder_right   : (x, y) pixel coords of right shoulder
            hip_left         : (x, y) pixel coords of left hip
            hip_right        : (x, y) pixel coords of right hip
            shoulder_mid     : (x, y) midpoint between shoulders
            hip_mid          : (x, y) midpoint between hips
            shoulder_width_px: pixel width between shoulders
            hip_width_px     : pixel width between hips
            torso_height_px  : pixel height from shoulder mid to hip mid
            image_shape      : (h, w) of the input image
        """
        h, w = image_bgr.shape[:2]

        # Convert BGR → RGB for MediaPipe
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        results = self._pose.process(rgb)

        if not results.pose_landmarks:
            return {"success": False, "image_shape": (h, w)}

        # Draw skeleton on a copy of the image
        annotated = image_bgr.copy()
        self._mp_draw.draw_landmarks(
            annotated,
            results.pose_landmarks,
            self._mp_pose.POSE_CONNECTIONS,
            self._mp_draw.DrawingSpec(color=(0, 255, 128), thickness=2, circle_radius=3),
            self._mp_draw.DrawingSpec(color=(255, 255, 255), thickness=2),
        )

        # Convert normalised landmarks → pixel coordinates
        lm = results.pose_landmarks.landmark
        landmarks_px = [(int(p.x * w), int(p.y * h)) for p in lm]

        # Extract key points
        sl = landmarks_px[self._LEFT_SHOULDER]
        sr = landmarks_px[self._RIGHT_SHOULDER]
        hl = landmarks_px[self._LEFT_HIP]
        hr = landmarks_px[self._RIGHT_HIP]

        shoulder_mid = ((sl[0] + sr[0]) // 2, (sl[1] + sr[1]) // 2)
        hip_mid      = ((hl[0] + hr[0]) // 2, (hl[1] + hr[1]) // 2)

        shoulder_width_px = int(abs(sl[0] - sr[0]))
        hip_width_px      = int(abs(hl[0] - hr[0]))
        torso_height_px   = int(abs(shoulder_mid[1] - hip_mid[1]))

        return {
            "success"          : True,
            "landmarks_px"     : landmarks_px,
            "annotated_image"  : annotated,
            "shoulder_left"    : sl,
            "shoulder_right"   : sr,
            "hip_left"         : hl,
            "hip_right"        : hr,
            "shoulder_mid"     : shoulder_mid,
            "hip_mid"          : hip_mid,
            "shoulder_width_px": shoulder_width_px,
            "hip_width_px"     : hip_width_px,
            "torso_height_px"  : torso_height_px,
            "image_shape"      : (h, w),
        }

    def close(self):
        """Release MediaPipe resources."""
        self._pose.close()
