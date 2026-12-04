"""Check the pinned runtime instead of trusting a setup stamp alone."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def check_runtime():
    from packaging.requirements import Requirement

    root = Path(__file__).resolve().parents[1]
    errors = []
    for line in (root / "requirements.lock").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        spec = Requirement(line)
        if spec.marker and not spec.marker.evaluate():
            continue
        try:
            installed = version(spec.name)
            if not spec.specifier.contains(installed):
                errors.append(
                    f"{spec.name}: expected {spec.specifier}, found {installed}"
                )
        except PackageNotFoundError:
            errors.append(f"{spec.name}: not installed")
    if errors:
        raise RuntimeError("Runtime requires repair: " + "; ".join(errors))
    import cv2
    import torch
    import ultralytics
    import fastapi
    import imageio_ffmpeg

    return {
        "torch": torch.__version__,
        "opencv": cv2.__version__,
        "ultralytics": ultralytics.__version__,
    }


if __name__ == "__main__":
    print(check_runtime())
