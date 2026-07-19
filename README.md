# SmartArena OS — Starter Kit

A working, from-scratch starting point for the smart-stadium / tournament-ops
idea: one **real** pipeline (a camera feeding a YOLO person-counter) wired
into the full control-room dashboard, with everything you haven't built
real sensors for yet running on realistic simulated data — so the whole
system is demoable today, and you replace simulation with real feeds one
piece at a time.

No paid APIs. No API keys. Everything here is free and runs on your own
machine.

```
smartarena-starter/
├── backend/
│   ├── main.py            FastAPI server + WebSocket that streams live data
│   ├── detector.py        The REAL part: YOLOv8n person counting
│   └── requirements.txt
├── frontend/
│   └── control-room-dashboard.html   Your dashboard, now data-driven
└── README.md               (this file)
```

---

## 1. What's real vs simulated (be upfront about this in demos)

| Piece | Status |
|---|---|
| Person detection & density for **two zones** (webcams/files/streams) | **Real** — YOLOv8n running locally for **Zone A3** and **Zone B1** |
| Other 10 stand zones | Simulated (randomised drift) |
| Gate queue wait times and load metrics | **Calibrated Simulation** — Uses real-world turnstile capacity (e.g. 8 scans/min per turnstile), arrivals distribution, and math modeling |
| Match scores / clocks | Simulated |
| SOP Feedback Loop & Routing | **Real** — Executing ingress routing recommendations dynamically re-routes simulated arrivals across Gates A-E |
| Data Persistence | **Real** — Local SQLite database logging snapshots, incidents, and recommendations over time, enabling dynamic post-match reports and historical graphs |
| Incident alerts | Simulated, but genuinely *triggered* by the (simulated) gate data crossing a threshold — same logic a real system would use |


This honesty is a strength, not a weakness — it shows judges/investors
exactly how much of the system is proven versus planned, which is more
credible than pretending it's all real.

---

## 2. Install (one-time)

Requires Python 3.10+ and a webcam (optional — it'll auto-fallback to
simulated data for that zone too if no camera is found).

```bash
cd smartarena-starter/backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

The first run downloads the YOLOv8n model weights automatically
(~6 MB, free, from Ultralytics' public GitHub release) and caches them
locally — no account or key needed.

---

## 3. Run it

```bash
uvicorn main:app --reload --port 8000
```

Open **http://localhost:8000** — that's your dashboard, served directly
by the backend, connected to a live WebSocket. The badge in the top bar
will read **live** once connected, and any zone reading from your actual
camera is marked with a small blue dot and a blue label on the stadium
bowl.

No camera? It still runs — that zone just reports simulated data too,
with a clear log line saying so (`detector.py` handles this
automatically).

---

## 4. How the real pipeline works (`detector.py`)

```
webcam / video file / RTSP URL
        │
        ▼
YOLOv8n  (COCO class 0 = "person", runs every 5th frame)
        │
        ▼
people_count  →  density = people_count / ZONE_CAPACITY
        │
        ▼
pushed to FastAPI, broadcast to every connected dashboard
```

To point it at a different source, edit the top of `detector.py`:

```python
VIDEO_SOURCE = 0                 # webcam
VIDEO_SOURCE = "sample.mp4"      # a recorded video file
VIDEO_SOURCE = "rtsp://..."      # a real IP camera stream
ZONE_CAPACITY = 40               # tune per camera during a real install
```

Test the detector on its own before running the full server:

```bash
python detector.py
```

---

## 5. Extending it — do these one at a time, in this order

1. **A second real camera.** Duplicate the `PersonCounter` pattern in
   `main.py` for a second `VIDEO_SOURCE`/`ZONE_NAME`, so two of your
   twelve stand zones are real instead of one. This is the single most
   convincing upgrade for a demo — "two live feeds, not one."
2. **Real gate queue length.** Same idea — a camera or an RFID/QR scan
   log at a doorway, converted into a queue-length estimate.
3. **Real match scoring.** Replace the `MATCHES` simulation in `main.py`
   with a small form/API endpoint your team (or a referee) posts score
   updates to; broadcast it the same way over the WebSocket. No paid
   sports-data API required for a demo — you control the input.
4. **Persistence.** Right now nothing is saved between runs. Add a
   free-tier database (Supabase or SQLite for local-only) to store
   zone/incident history for the "Historical Analytics" screen from the
   concept doc.
5. **Deploy it publicly.** Free tiers that work well for this stack:
   Render or Railway (backend), or bundle frontend+backend together and
   deploy as one service. A public URL you can hand someone beats a
   localhost demo every time.

---

## 6. What to actually show in a demo

1. Open the dashboard live on your laptop.
2. Point your webcam at yourself / a few people in frame.
3. Walk in and out of frame — the "A3 ●" wedge on the stadium bowl should
   visibly rise and fall in real time, because it's genuinely counting
   people, not playing back a canned animation.
4. Say, plainly: "This one zone is a real camera and a real detection
   model running locally. The rest of the venue is simulated the same
   way it would look once we install more cameras — here's the plan for
   that," and point to the roadmap section of the concept doc.

That's a stronger pitch than a fully-fake polished demo, because it's
verifiable in the room.

---

## 7. Troubleshooting

- **"Could not open source 0"** — no webcam detected, or another app is
  using it. The system will still run on simulated data for that zone;
  close other apps using the camera and restart if you want it real.
- **Model download fails** — check your network allows
  `github.com` / `githubusercontent.com`; the weights come from
  Ultralytics' public release, not a paid endpoint.
- **Dashboard shows "demo data" and never flips to "live"** — you're
  probably opening `control-room-dashboard.html` directly as a file
  instead of via `http://localhost:8000`. Open it through the server so
  the WebSocket has a real host to connect to.
