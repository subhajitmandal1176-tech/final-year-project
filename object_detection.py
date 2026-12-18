
import cv2
import os
from collections import Counter
from ultralytics import YOLO

VEHICLE_CLASSES = {
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    7: "Truck"
}

model = None


def load_model():
    global model

    if model is None:
        model = YOLO("yolov8n.pt")

    return model


def detect_objects(frame):
    detector = load_model()

    results = detector.predict(
        frame,
        classes=list(VEHICLE_CLASSES.keys()),
        conf=0.25,
        verbose=False
    )

    detected_vehicles = []

    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            x1, y1, x2, y2 = map(
                int, box.xyxy[0].tolist()
            )

            detected_vehicles.append({
                "vehicle": VEHICLE_CLASSES[class_id],
                "confidence": round(confidence, 2),
                "box": [x1, y1, x2, y2]
            })

    return detected_vehicles


def process_video(video_path, output_path):

    detector = load_model()

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise ValueError("Unable to open input video.")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if width <= 0 or height <= 0:
        cap.release()
        raise ValueError("Invalid video dimensions.")

    os.makedirs(
        os.path.dirname(output_path) or ".",
        exist_ok=True
    )

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height)
    )

    if not writer.isOpened():
        cap.release()
        raise ValueError("Unable to create output video.")

    tracked_classes = {}
    frame_count = 0

    try:
        while True:

            ret, frame = cap.read()

            if not ret:
                break

            results = detector.track(
                frame,
                persist=True,
                tracker="bytetrack.yaml",
                classes=list(VEHICLE_CLASSES.keys()),
                conf=0.25,
                verbose=False
            )

            annotated_frame = frame.copy()

            for result in results:

                if result.boxes is None:
                    continue

                boxes = result.boxes

                if boxes.id is None:
                    continue

                track_ids = boxes.id.int().cpu().tolist()
                class_ids = boxes.cls.int().cpu().tolist()
                coordinates = boxes.xyxy.int().cpu().tolist()

                for track_id, class_id, box in zip(
                    track_ids, class_ids, coordinates
                ):

                    vehicle_name = VEHICLE_CLASSES.get(class_id)

                    if vehicle_name is None:
                        continue

                    tracked_classes[track_id] = vehicle_name

                    x1, y1, x2, y2 = box

                    cv2.rectangle(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 0),
                        2
                    )

                    label = f"{vehicle_name} ID:{track_id}"

                    cv2.putText(
                        annotated_frame,
                        label,
                        (x1, max(y1 - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 0),
                        2
                    )

            total = len(tracked_classes)

            cv2.putText(
                annotated_frame,
                f"Unique Vehicles: {total}",
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 0, 255),
                2
            )

            writer.write(annotated_frame)
            frame_count += 1

    finally:
        cap.release()
        writer.release()

    vehicle_counts = dict(
        Counter(tracked_classes.values())
    )

    for vehicle in VEHICLE_CLASSES.values():
        vehicle_counts.setdefault(vehicle, 0)

    return {
        "total_vehicles": len(tracked_classes),
        "vehicle_counts": vehicle_counts,
        "processed_frames": frame_count,
        "output_video": str(output_path)
    }
