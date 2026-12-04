"""Two-detector, conservative head -> person -> motorcycle association rules.

These are plausible geometric associations, not rider identity or certified accuracy.
Unknown/ambiguous regions never become automatically saved candidates.
"""

import hashlib
import importlib.metadata
import platform
from pathlib import Path

import cv2

CODE_VERSION = "2.1.0"
RULE_VERSION = "head-person-motorcycle-v1"


def intersection(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )


def area(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def iou(a, b):
    common = intersection(a, b)
    union = area(a) + area(b) - common
    return common / union if union else 0.0


class RecentCandidates:
    def __init__(self, window=2.0, overlap=0.35):
        self.window, self.overlap, self.items = window, overlap, []

    def new_indices(self, boxes, seconds):
        self.items = [x for x in self.items if seconds - x["time"] <= self.window]
        available, fresh = set(range(len(self.items))), []
        for index, box in enumerate(boxes):
            score, matched = max(
                [(iou(box, self.items[j]["box"]), j) for j in available],
                default=(0, -1),
            )
            if score >= self.overlap:
                available.remove(matched)
                self.items[matched] = {"box": box, "time": seconds}
            else:
                fresh.append(index)
                self.items.append({"box": box, "time": seconds})
        return fresh


def associate_heads(heads, people, motorcycles, shape, save_threshold=0.7):
    height, width = shape[:2]
    output, used_people = [], set()
    for head in sorted(heads, key=lambda h: h["confidence"], reverse=True):
        result = {
            **head,
            "association": {
                "status": "Unknown",
                "reason": "No unambiguous motorcycle-rider association.",
            },
        }
        box = head["box"]
        bw, bh = box[2] - box[0], box[3] - box[1]
        conflict = any(
            other is not head
            and other["label"] != head["label"]
            and iou(box, other["box"]) >= 0.4
            for other in heads
        )
        if head.get("quality_reason"):
            result["association"]["reason"] = head["quality_reason"]
        elif conflict:
            result["association"][
                "reason"
            ] = "Conflicting helmet labels for the same head region."
        elif min(bw, bh) < max(8, min(width, height) * 0.012):
            result["association"][
                "reason"
            ] = "Head region is too small for a suitable observation."
        elif head["confidence"] < save_threshold:
            result["association"][
                "reason"
            ] = "Helmet-status confidence is below the save threshold."
        else:
            possible_people = []
            for person_index, person in enumerate(people):
                p = person["box"]
                ph = p[3] - p[1]
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if (
                    person_index not in used_people
                    and person["confidence"] >= 0.35
                    and ph > 0
                    and area(box) > 0
                    and intersection(box, p) / area(box) >= 0.65
                    and p[0] <= cx <= p[2]
                    and p[1] - 0.08 * ph <= cy <= p[1] + 0.40 * ph
                ):
                    possible_people.append((person_index, person))
            if len(possible_people) == 1:
                person_index, person = possible_people[0]
                p = person["box"]
                choices = []
                for bike_index, bike in enumerate(motorcycles):
                    b = bike["box"]
                    bw2, bh2 = b[2] - b[0], b[3] - b[1]
                    overlap_x = max(0, min(p[2], b[2]) - max(p[0], b[0]))
                    if (
                        bike["confidence"] >= 0.35
                        and min(bw2, bh2) > 0
                        and overlap_x / max(1, min(p[2] - p[0], bw2)) >= 0.4
                        and b[0] - 0.1 * bw2 <= (p[0] + p[2]) / 2 <= b[2] + 0.1 * bw2
                        and p[1] < b[1] + 0.35 * bh2
                        and p[3] > b[1] + 0.15 * bh2
                        and intersection(p, b) / max(1, area(p)) >= 0.12
                    ):
                        choices.append((bike_index, bike))
                if len(choices) == 1:
                    bike_index, bike = choices[0]
                    used_people.add(person_index)
                    result["association"] = {
                        "status": "associated",
                        "reason": "Head in upper person region; person overlaps one motorcycle.",
                        "person_box": person["box"],
                        "person_confidence": person["confidence"],
                        "motorcycle_box": bike["box"],
                        "motorcycle_confidence": bike["confidence"],
                        "person_index": person_index,
                        "motorcycle_index": bike_index,
                        "rule_version": RULE_VERSION,
                    }
                elif len(choices) > 1:
                    result["association"][
                        "reason"
                    ] = "Multiple plausible motorcycles: association is ambiguous."
            elif len(possible_people) > 1:
                result["association"][
                    "reason"
                ] = "Multiple plausible people: head association is ambiguous."
        output.append(result)
    return output


def head_quality(frame, box):
    """Low detail is uncertain, never evidence of an uncovered head."""
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = map(int, box)
    crop = frame[max(0, y1) : min(h, y2), max(0, x1) : min(w, x2)]
    if crop.size == 0 or min(crop.shape[:2]) < 8:
        return "Head crop is too small or outside the readable image."
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    if cv2.Laplacian(gray, cv2.CV_64F).var() < 12:
        return (
            "Head crop is blurred or has too little detail for a suitable observation."
        )
    return None


class Detector:
    def __init__(self, head_path, context_path):
        self.head_path, self.context_path = Path(head_path), Path(context_path)
        self.head_model = self.context_model = None
        self.loaded_manifest = None
        self.load_error = None

    @property
    def available(self):
        return self.head_path.is_file() and self.context_path.is_file()

    def load(self):
        if self.loaded_manifest:
            return
        from ultralytics import YOLO
        import torch

        if not self.available:
            raise RuntimeError(
                "Both models/best.pt and models/yolov8n.pt are required."
            )
        torch.set_num_threads(max(1, min(4, __import__("os").cpu_count() or 1)))
        try:
            head_hash = hashlib.sha256(self.head_path.read_bytes()).hexdigest()
            context_hash = hashlib.sha256(self.context_path.read_bytes()).hexdigest()
            heads = YOLO(str(self.head_path), task="detect")
            context = YOLO(str(self.context_path), task="detect")
            if not {"with helmet", "without helmet"}.issubset(
                {str(n).lower() for n in heads.names.values()}
            ):
                raise RuntimeError(
                    "Helmet weights must include With Helmet and Without Helmet classes."
                )
            if context.names.get(0) != "person" or context.names.get(3) != "motorcycle":
                raise RuntimeError(
                    "Context weights must use the COCO person/motorcycle mapping."
                )
            if (
                head_hash != hashlib.sha256(self.head_path.read_bytes()).hexdigest()
                or context_hash
                != hashlib.sha256(self.context_path.read_bytes()).hexdigest()
            ):
                raise RuntimeError(
                    "A weights file changed while loading. Retry with stable model files."
                )
            self.head_model, self.context_model = heads, context
            self.loaded_manifest = {
                "code_version": CODE_VERSION,
                "association_rule": RULE_VERSION,
                "code_sha256": hashlib.sha256(
                    b"".join(
                        p.read_bytes()
                        for p in sorted(Path(__file__).parent.glob("*.py"))
                    )
                ).hexdigest(),
                "head_weights_sha256": head_hash,
                "context_weights_sha256": context_hash,
                "head_classes": heads.names,
                "context_classes": {0: "person", 3: "motorcycle"},
                "inference_confidence": 0.25,
                "context_confidence": 0.35,
                "image_size": 640,
                "device": "cpu",
                "libraries": {
                    name: importlib.metadata.version(name)
                    for name in ["torch", "ultralytics", "opencv-python"]
                },
                "python": platform.python_version(),
                "platform": platform.platform(),
                "processor": platform.processor(),
                "head_detail_laplacian_min": 12,
            }
            self.load_error = None
        except Exception as error:
            self.head_model = self.context_model = None
            self.load_error = str(error)
            raise

    @staticmethod
    def boxes(result, names):
        return [
            {
                "label": names[int(b.cls.item())],
                "confidence": float(b.conf.item()),
                "box": b.xyxy[0].cpu().tolist(),
            }
            for b in result.boxes
        ]

    def predict(self, frame, threshold):
        self.load()
        heads = self.boxes(
            self.head_model.predict(
                frame, conf=0.25, imgsz=640, device="cpu", verbose=False
            )[0],
            self.head_model.names,
        )
        heads = [h for h in heads if h["label"] in {"With Helmet", "Without Helmet"}]
        for head in heads:
            head["quality_reason"] = head_quality(frame, head["box"])
        context = self.boxes(
            self.context_model.predict(
                frame, classes=[0, 3], conf=0.35, imgsz=640, device="cpu", verbose=False
            )[0],
            self.context_model.names,
        )
        return associate_heads(
            heads,
            [p for p in context if p["label"] == "person"],
            [p for p in context if p["label"] == "motorcycle"],
            frame.shape,
            threshold,
        )


def draw_detections(frame, detections, threshold):
    result = frame.copy()
    for detection in detections:
        associated = detection.get("association", {}).get("status") == "associated"
        suitable = associated and detection["confidence"] >= threshold
        color = (
            ((210, 190, 20) if detection["label"] == "With Helmet" else (68, 88, 248))
            if suitable
            else (170, 181, 189)
        )
        x1, y1, x2, y2 = map(int, detection["box"])
        label = detection["label"] if suitable else "Unknown"
        text = f"{label} {detection['confidence']:.2f}"
        cv2.rectangle(result, (x1, y1), (x2, y2), color, 2)
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        ty = max(th + 8, y1)
        cv2.rectangle(
            result,
            (x1, ty - th - 8),
            (min(frame.shape[1] - 1, x1 + tw + 8), ty),
            color,
            -1,
        )
        cv2.putText(
            result,
            text,
            (x1 + 4, ty - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (12, 20, 25),
            1,
            cv2.LINE_AA,
        )
    return result
