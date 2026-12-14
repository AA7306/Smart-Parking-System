import cv2
from ultralytics import YOLO
import requests
import os

# ---------------- CONFIGURATION ----------------
PI_URL = os.getenv(
    "PARKING_PI_URL",
    "http://127.0.0.1:5000/update"
)

CAMERA_SOURCE = os.getenv("PARKING_CAMERA_SOURCE", "0")

# Convert webcam number into integer
if CAMERA_SOURCE.isdigit():
    CAMERA_SOURCE = int(CAMERA_SOURCE)

# ---------------- MODEL ----------------
model = YOLO("runs/detect/train/weights/best.pt")

# ---------------- CAMERA ----------------
cap = cv2.VideoCapture(CAMERA_SOURCE)
# ---------------- PARKING SLOTS ----------------
SLOTS = {
    "S1": (50, 100, 200, 350),
    "S2": (250, 100, 400, 350),
    "S3": (450, 100, 600, 350)
}

slot_status = {slot: False for slot in SLOTS}
frame_count = 0

print("Smart Parking Started (Laptop Side)")

# ---------------- MAIN LOOP ----------------
while True:
    ret, frame = cap.read()
    if not ret:
        print("Camera not working")
        break

    frame = cv2.resize(frame, (640, 480))
    display = frame.copy()
    frame_count += 1

    # Run YOLO every 2 frames (performance boost)
    if frame_count % 2 == 0:

        results = model(frame, conf=0.3, imgsz=640)

        # Reset slot status
        for slot in slot_status:
            slot_status[slot] = False

        for result in results:
            for box in result.boxes:
                cls = int(box.cls[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                class_name = model.names[cls]

                # Detect only cars
                if class_name == "car":

                    # Draw bounding box
                    cv2.rectangle(display, (x1, y1), (x2, y2), (255, 0, 0), 2)

                    # Use center point (more accurate)
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2

                    # Check slot overlap
                    for slot_name, (sx1, sy1, sx2, sy2) in SLOTS.items():
                        if sx1 < cx < sx2 and sy1 < cy < sy2:
                            slot_status[slot_name] = True

        # ---------------- SEND DATA TO PI ----------------
        try:
            requests.post(PI_URL, json=slot_status, timeout=0.5)
        except:
            print("Could not connect to Raspberry Pi")

    # ---------------- DRAW SLOTS ----------------
    for slot_name, (sx1, sy1, sx2, sy2) in SLOTS.items():

        if slot_status[slot_name]:
            
            color = (0, 0, 255)
            text = f"{slot_name}: Occupied"
        else:
            color = (0, 255, 0)
            text = f"{slot_name}: Free"

        cv2.rectangle(display, (sx1, sy1), (sx2, sy2), color, 2)
        cv2.putText(display, text, (sx1, sy1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    cv2.imshow("Smart Parking - Laptop", display)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# ---------------- CLEANUP ----------------
cap.release()
cv2.destroyAllWindows()