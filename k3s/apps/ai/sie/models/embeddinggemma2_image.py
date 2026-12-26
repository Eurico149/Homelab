from __future__ import annotations

import ctypes
import re
from typing import Any, ClassVar

import numpy as np
import torch
from torch.nn import functional
from transformers import AutoProcessor

from sie_server.adapters._spec import AdapterSpec
from sie_server.adapters.pytorch_embedding_tf5.adapter import PyTorchEmbeddingTF5Adapter
from sie_server.core.inference_output import EncodeOutput
from sie_server.types.inputs import InvalidInputError, decode_image

MODEL_INPUTS = ("input_ids", "attention_mask", "pixel_values", "image_position_ids")
IMAGE_TOKENS = (70, 140, 280, 560)
DEFAULT_IMAGE_TOKENS = 280


class EmbeddingGemma2ImageAdapter(PyTorchEmbeddingTF5Adapter):
    spec: ClassVar[AdapterSpec] = AdapterSpec(
        inputs=("text", "image"),
        outputs=("dense",),
        unload_fields=("_model", "_tokenizer", "_processor", "_dense_dim"),
    )

    def load(self, device: str) -> None:
        super().load(device)
        self._processor = AutoProcessor.from_pretrained(self._model_name_or_path, revision=self._revision)

    def unload(self) -> None:
        super().unload()
        ctypes.CDLL("libc.so.6").malloc_trim(0)

    def encode(
        self,
        items: list[Any],
        output_types: list[str],
        *,
        instruction: str | None = None,
        is_query: bool = False,
        prepared_items: Any = None,
        options: dict[str, Any] | None = None,
    ) -> EncodeOutput:
        self._check_loaded()
        opts = options or {}
        dim = self._resolve_truncate_dim(opts.get("truncate_dim")) or self._dense_dim
        image_tokens = opts.get("image_tokens", DEFAULT_IMAGE_TOKENS)
        if image_tokens not in IMAGE_TOKENS:
            raise InvalidInputError(f"options.image_tokens must be one of {IMAGE_TOKENS}, got {image_tokens!r}")
        rows: list[Any] = [None] * len(items)
        text_only = [index for index, item in enumerate(items) if not item.images]
        if text_only:
            encoded = super().encode(
                [items[index] for index in text_only],
                output_types,
                instruction=instruction,
                is_query=is_query,
                options=options,
            )
            for index, row in zip(text_only, encoded.dense, strict=True):
                rows[index] = row
        for index, item in enumerate(items):
            if item.images:
                rows[index] = self._encode_images(item, index, dim, image_tokens)
        return EncodeOutput(dense=np.stack(rows), batch_size=len(items), is_query=is_query, dense_dim=dim)

    def _encode_images(self, item: Any, index: int, dim: int, image_tokens: int) -> np.ndarray:
        images = [decode_image(image, item_index=index, image_index=i) for i, image in enumerate(item.images)]
        text = re.sub(r"<\|(image|video|audio)\|>", " ", item.text or "")
        prompt = " ".join([self._processor.image_token] * len(images) + ([text] if text.strip() else []))
        batch = self._processor(
            images=[images],
            text=[prompt],
            images_kwargs={"max_soft_tokens": image_tokens},
            return_tensors="pt",
        )
        if batch["input_ids"].shape[1] > self._max_seq_length:
            raise InvalidInputError(f"item {index} is longer than {self._max_seq_length} tokens")
        inputs = {key: batch[key].to(self._device) for key in MODEL_INPUTS}
        with torch.inference_mode():
            hidden = self._model(**inputs).last_hidden_state
            pooled = self._apply_pooling(hidden, inputs["attention_mask"], pooling="mean")
            return functional.normalize(pooled[0, :dim].float(), dim=-1).cpu().numpy()
