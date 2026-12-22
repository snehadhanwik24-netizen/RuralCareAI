
from pathlib import Path

from PIL import Image
from ultralytics import YOLO

MODEL_PATH = (
    Path(__file__).resolve().parent
    / "weights"
    / "yolov8_localization_fractureAtlas.pt"
)

MODEL = None


def get_fracture_model():
    """Load the fracture detection model once and reuse it."""
    global MODEL

    if MODEL is None:
        if not MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"Fracture model not found: {MODEL_PATH}"
            )

        MODEL = YOLO(str(MODEL_PATH))

    return MODEL


def predict_fracture(image_file, confidence=0.25):
    """Return experimental fracture detections in original-image coordinates."""
    model = get_fracture_model()
    image_file.seek(0)

    with Image.open(image_file) as uploaded_image:
        image = uploaded_image.convert("RGB")

    image_width, image_height = image.size

    results = model.predict(
        source=image,
        conf=confidence,
        verbose=False,
    )

    result = results[0]
    detections = []

    for box in result.boxes:
        coordinates = box.xyxy[0].tolist()

        x1, y1, x2, y2 = coordinates

        # Keep coordinates within the original image dimensions.
        x1 = max(0.0, min(float(x1), float(image_width)))
        y1 = max(0.0, min(float(y1), float(image_height)))
        x2 = max(0.0, min(float(x2), float(image_width)))
        y2 = max(0.0, min(float(y2), float(image_height)))

        detections.append({
            "label": model.names[int(box.cls.item())],
            "confidence": round(float(box.conf.item()), 4),
            "box": [
                round(x1, 2),
                round(y1, 2),
                round(x2, 2),
                round(y2, 2),
            ],
        })

    return {
        "model": "FracAtlas YOLOv8",
        "image_width": image_width,
        "image_height": image_height,
        "detections": detections,
        "disclaimer": (
            "Experimental fracture detection only. "
            "Not clinically validated and not a diagnosis. "
            "Do not use this result to guide treatment."
        ),
    }
