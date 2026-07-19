"""
detector.py
-----------
The ONE real, non-simulated pipeline in this starter kit:

  camera / video file  -->  YOLOv8n person detection  -->  live people-count
  -->  density % for that zone  -->  pushed to the dashboard over WebSocket

No API key, no paid service. The model (yolov8n.pt) downloads once from
Ultralytics' public GitHub release and then runs 100% locally.

Everything else in this starter kit (other gates, other stands, match
scores) is simulated so you can see the *whole* dashboard working before
you've wired up more cameras. Swap simulation for real feeds one zone at
a time using this file as the template.
"""

import time
import threading
from dataclasses import dataclass
from ultralytics import YOLO

# ---------------------------------------------------------------------
# Config — edit these for your own pilot
# ---------------------------------------------------------------------
VIDEO_SOURCE = 0          # 0 = default webcam. Or a file path / RTSP URL,
                           # e.g. "sample_footage.mp4" or "rtsp://camera-ip/stream"
ZONE_NAME = "A3"          # which dashboard zone this camera feeds
ZONE_CAPACITY = 40        # "people at 100% density" for this camera's field of view
                           # -> tune this per-camera during real installation
DETECT_EVERY_N_FRAMES = 5 # run YOLO every Nth frame to save CPU (raise this on weak hardware)


@dataclass
class ZoneReading:
    zone: str
    people_count: int
    density: float          # 0.0 - 1.0+
    timestamp: float


class PersonCounter:
    """Wraps YOLOv8n and exposes the latest zone density reading."""

    def __init__(self, source=VIDEO_SOURCE, zone_name=ZONE_NAME, capacity=ZONE_CAPACITY):
        self.source = source
        self.zone_name = zone_name
        self.capacity = capacity
        self.model = YOLO("yolov8n.pt")   # auto-downloads on first run, then cached
        self.latest: ZoneReading | None = None
        self._stop = False

    def start(self):
        """Run detection in a background thread so it doesn't block the API server."""
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()
        return t

    def stop(self):
        self._stop = True

    def _loop(self):
        import cv2
        cap = cv2.VideoCapture(self.source)
        if not cap.isOpened():
            print(f"[detector] Could not open source {self.source!r}. "
                  f"Falling back to a synthetic reading so the demo still runs.")
            self._synthetic_loop()
            return

        frame_i = 0
        while not self._stop:
            ok, frame = cap.read()
            if not ok:
                # loop a video file back to the start; a webcam drop just retries
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            frame_i += 1
            if frame_i % DETECT_EVERY_N_FRAMES != 0:
                continue

            # classes=[0] => COCO class 0 is "person"
            results = self.model.predict(source=frame, classes=[0], verbose=False)
            count = len(results[0].boxes)
            density = round(count / self.capacity, 3)

            self.latest = ZoneReading(
                zone=self.zone_name,
                people_count=count,
                density=density,
                timestamp=time.time(),
            )
        cap.release()

    def _synthetic_loop(self):
        """Used only if no camera is available, so the rest of the stack still demos."""
        import random
        while not self._stop:
            count = random.randint(5, self.capacity)
            self.latest = ZoneReading(
                zone=self.zone_name,
                people_count=count,
                density=round(count / self.capacity, 3),
                timestamp=time.time(),
            )
            time.sleep(2)

    def get_reading(self) -> ZoneReading | None:
        return self.latest


if __name__ == "__main__":
    # Quick manual test: `python detector.py`
    # Prints live zone density to the terminal for 20 seconds.
    pc = PersonCounter()
    pc.start()
    for _ in range(10):
        time.sleep(2)
        r = pc.get_reading()
        print(r)
