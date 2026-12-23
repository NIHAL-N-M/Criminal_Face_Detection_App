#!/usr/bin/env python3
"""
Standalone Real-Time Face Recognition Webcam Streamer for FraudLens Technologies LLP.
Runs in its own process with native OpenCV GUI thread and shared Django recognition helpers.
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project28.settings')
os.environ['OPENCV_AVFOUNDATION_SKIP_AUTH'] = '1'

import django
django.setup()

import cv2
import numpy as np
import face_recognition
from facerecognititon.views import (
    _get_known_face_encodings,
    _log_wanted_sighting,
    _match_face_encoding,
)


def main():
    known = _get_known_face_encodings()
    print(f"[INFO] Loaded {len(known['encodings'])} face profiles.", flush=True)

    print("[INFO] Initializing optical camera sensor (0)...", flush=True)
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Cannot access camera. Ensure camera permissions are granted.", file=sys.stderr, flush=True)
        sys.exit(1)

    window_name = "FraudLens AI - Live Surveillance"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 800, 600)

    print("[INFO] Surveillance feed active. Press 'q' in the video window to stop.", flush=True)

    try:
        import subprocess
        subprocess.run(
            ['osascript', '-e', 'tell application "System Events" to set frontmost of process "Python" to true'],
            stderr=subprocess.DEVNULL,
            timeout=1,
        )
    except Exception:
        pass

    process_this_frame = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                print("[WARN] Failed to read frame from camera stream.", file=sys.stderr, flush=True)
                break

            process_this_frame += 1
            display_frame = frame.copy()
            h, _ = display_frame.shape[:2]

            # Process AI face match every 3 frames for smooth FPS
            if process_this_frame % 3 == 0:
                small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
                rgb_small = np.ascontiguousarray(cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB), dtype=np.uint8)

                face_locations = face_recognition.face_locations(rgb_small, model="hog")
                face_encodings = face_recognition.face_encodings(rgb_small, face_locations)

                for (top, right, bottom, left), face_enc in zip(face_locations, face_encodings):
                    top *= 2
                    right *= 2
                    bottom *= 2
                    left *= 2

                    res = _match_face_encoding(face_enc, known, tolerance=0.55)
                    if res['matched']:
                        name = f"{res['name']} ({res['confidence']}%)"
                        status = res['status']
                        if res['is_wanted']:
                            color = (0, 0, 255)
                            try:
                                _log_wanted_sighting(res)
                            except Exception as dbe:
                                print(f"[WARN] Failed to log spotted record: {dbe}", flush=True)
                        else:
                            color = (255, 200, 0)
                    else:
                        name = "Unknown"
                        status = "Not Registered"
                        color = (0, 255, 0)

                    cv2.rectangle(display_frame, (left, top), (right, bottom), color, 2)
                    cv2.rectangle(display_frame, (left, max(0, top - 24)), (right, top), color, cv2.FILLED)
                    cv2.putText(display_frame, status, (left + 6, max(0, top - 6)),
                                cv2.FONT_HERSHEY_DUPLEX, 0.55, (255, 255, 255), 1)
                    cv2.rectangle(display_frame, (left, bottom), (right, bottom + 24), color, cv2.FILLED)
                    cv2.putText(display_frame, name, (left + 6, bottom + 18),
                                cv2.FONT_HERSHEY_DUPLEX, 0.55, (255, 255, 255), 1)

            cv2.putText(display_frame, "LIVE FEED - FRAUDLENS HQ SURVEILLANCE", (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            cv2.putText(display_frame, "Press 'q' to close camera window", (20, h - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

            cv2.imshow(window_name, display_frame)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("[INFO] Webcam feed terminated cleanly.", flush=True)


if __name__ == '__main__':
    main()
