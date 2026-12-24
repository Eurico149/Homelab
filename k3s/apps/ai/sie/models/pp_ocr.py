from __future__ import annotations

import ctypes
from typing import Any, ClassVar

import cv2
import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForObjectDetection, AutoModelForTextRecognition

from sie_server.adapters._base_adapter import BaseAdapter
from sie_server.adapters._spec import AdapterSpec
from sie_server.core.inference_output import ExtractOutput
from sie_server.types.inputs import InvalidInputError, decode_image
from sie_server.types.responses import Entity


def reading_order(boxes: list[np.ndarray]) -> list[int]:
    rows: list[list[int]] = []
    for index in sorted(range(len(boxes)), key=lambda i: boxes[i][:, 1].mean()):
        box = boxes[index]
        if rows:
            first = boxes[rows[-1][0]]
            height = min(np.ptp(box[:, 1]), np.ptp(first[:, 1]))
            if abs(box[:, 1].mean() - first[:, 1].mean()) < height / 2:
                rows[-1].append(index)
                continue
        rows.append([index])
    return [index for row in rows for index in sorted(row, key=lambda i: boxes[i][:, 0].min())]


def crop_line(image: np.ndarray, box: np.ndarray) -> np.ndarray:
    top_left, top_right, bottom_right, bottom_left = box.astype(np.float32)
    width = int(max(np.linalg.norm(top_right - top_left), np.linalg.norm(bottom_right - bottom_left), 1))
    height = int(max(np.linalg.norm(bottom_left - top_left), np.linalg.norm(bottom_right - top_right), 1))
    target = np.array([[0, 0], [width, 0], [width, height], [0, height]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(box.astype(np.float32), target)
    crop = cv2.warpPerspective(
        image, matrix, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )
    return np.rot90(crop).copy() if height >= 1.5 * width else crop


class PPOCRAdapter(BaseAdapter):
    spec: ClassVar[AdapterSpec] = AdapterSpec(
        inputs=("image",),
        outputs=("json",),
        unload_fields=("_model", "_processor", "_rec_model", "_rec_processor"),
    )

    def __init__(
        self,
        model_name_or_path: str,
        *,
        rec_model: str,
        rec_revision: str,
        max_side: int = 2048,
        revision: str | None = None,
        compute_precision: str = "float32",
        **kwargs: Any,
    ) -> None:
        self._model_name_or_path = str(model_name_or_path)
        self._revision = revision
        self._rec_name = rec_model
        self._rec_revision = rec_revision
        self._max_side = max_side
        self._compute_precision = compute_precision
        self._model: Any = None
        self._processor: Any = None
        self._rec_model: Any = None
        self._rec_processor: Any = None
        self._device: str | None = None

    def load(self, device: str) -> None:
        self._device = device
        dtype = self._resolve_dtype()
        det = {"pretrained_model_name_or_path": self._model_name_or_path, "revision": self._revision}
        rec = {"pretrained_model_name_or_path": self._rec_name, "revision": self._rec_revision}
        self._processor = AutoImageProcessor.from_pretrained(**det)
        self._rec_processor = AutoImageProcessor.from_pretrained(**rec)
        self._rec_model = AutoModelForTextRecognition.from_pretrained(**rec, dtype=dtype).to(device).eval()
        self._model = AutoModelForObjectDetection.from_pretrained(**det, dtype=dtype).to(device).eval()

    def unload(self) -> None:
        super().unload()
        ctypes.CDLL("libc.so.6").malloc_trim(0)

    def extract(
        self,
        items: list[Any],
        *,
        labels: list[str] | None = None,
        output_schema: dict[str, Any] | None = None,
        instruction: str | None = None,
        options: dict[str, Any] | None = None,
        prepared_items: Any = None,
    ) -> ExtractOutput:
        self._check_loaded()
        for index, item in enumerate(items):
            if len(item.images or []) != 1:
                raise InvalidInputError(f"item {index} must have exactly one image")
        lines = [self._read(decode_image(item.images[0], item_index=i)) for i, item in enumerate(items)]
        return ExtractOutput(
            entities=lines,
            data=[{"text": "\n".join(line["text"] for line in item_lines)} for item_lines in lines],
            batch_size=len(items),
        )

    @torch.inference_mode()
    def _read(self, image: Image.Image) -> list[Entity]:
        inputs = self._processor(images=image, max_side_limit=self._max_side, return_tensors="pt")
        outputs = self._model(pixel_values=inputs["pixel_values"].to(self._device))
        found = self._processor.post_process_object_detection(
            outputs,
            target_sizes=inputs["target_sizes"],
            threshold=0.2,
            box_threshold=0.45,
            max_candidates=3000,
            unclip_ratio=1.4,
        )[0]
        boxes = [np.asarray(box) for box in found["boxes"].tolist()]
        pixels = np.asarray(image)
        lines: list[Entity] = []
        for index in reading_order(boxes):
            box = boxes[index]
            crop = self._rec_processor(images=Image.fromarray(crop_line(pixels, box)), return_tensors="pt")
            logits = self._rec_model(pixel_values=crop["pixel_values"].to(self._device))
            result = self._rec_processor.post_process_text_recognition(logits)[0]
            if not result["text"].strip():
                continue
            left, top = box.min(axis=0)
            width, height = np.ptp(box, axis=0)
            lines.append(
                Entity(
                    text=result["text"],
                    label="text",
                    score=float(result["score"]),
                    bbox=[int(left), int(top), int(width), int(height)],
                )
            )
        return lines
