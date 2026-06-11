#!/usr/bin/env python
"""Test script to check if OpenCV window appears"""
import cv2
import sys
import os

# Set environment variable for macOS
os.environ['OPENCV_AVFOUNDATION_SKIP_AUTH'] = '1'

print("Opening camera...")
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("ERROR: Cannot open camera")
    sys.exit(1)

print("Camera opened. Creating window...")
cv2.namedWindow('Video', cv2.WINDOW_NORMAL)
cv2.resizeWindow('Video', 640, 480)

print("Window created. Starting video capture...")
print("Press 'q' to quit")

frame_count = 0
while True:
    ret, frame = cap.read()
    if not ret:
        print("Failed to read frame")
        break
    
    frame_count += 1
    if frame_count % 30 == 0:
        print(f"Frames processed: {frame_count}")
    
    cv2.imshow('Video', frame)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("Quit pressed")
        break

cap.release()
cv2.destroyAllWindows()
print("Done")

