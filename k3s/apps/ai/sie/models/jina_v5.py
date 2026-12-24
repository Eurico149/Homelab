from __future__ import annotations

import ctypes
from typing import Any, ClassVar

import torch
from peft import PeftModel
from torch.nn import functional
from transformers import EuroBertConfig, EuroBertModel, PreTrainedTokenizerFast

from sie_server.adapters._base_adapter import BaseAdapter
from sie_server.adapters._spec import AdapterSpec
from sie_server.core.inference_output import EncodeOutput
from sie_server.types.inputs import InvalidInputError

TASKS = ("retrieval", "text-matching", "clustering", "classification")
TRUNCATE_DIMS = (32, 64, 128, 256, 512, 768)


class JinaV5Adapter(BaseAdapter):
    spec: ClassVar[AdapterSpec] = AdapterSpec(
        inputs=("text",),
        outputs=("dense",),
        unload_fields=("_model", "_tokenizer"),
    )

    def __init__(
        self,
        model_name_or_path: str,
        *,
        revision: str | None = None,
        max_seq_length: int = 8192,
        dense_dim: int = 768,
        compute_precision: str = "float32",
    ) -> None:
        self._model_name_or_path = str(model_name_or_path)
        self._revision = revision
        self._max_seq_length = max_seq_length
        self._dense_dim = dense_dim
        self._compute_precision = compute_precision
        self._model: Any = None
        self._tokenizer: Any = None
        self._device: str | None = None

    def load(self, device: str) -> None:
        self._device = device
        source = {"pretrained_model_name_or_path": self._model_name_or_path, "revision": self._revision}
        self._tokenizer = PreTrainedTokenizerFast.from_pretrained(**source, padding_side="right")
        base = EuroBertModel.from_pretrained(
            **source,
            config=EuroBertConfig.from_pretrained(**source),
            dtype=self._resolve_dtype(),
        )
        model = PeftModel.from_pretrained(
            base,
            self._model_name_or_path,
            adapter_name=TASKS[0],
            subfolder=f"adapters/{TASKS[0]}",
            revision=self._revision,
        )
        for task in TASKS[1:]:
            model.load_adapter(
                self._model_name_or_path,
                adapter_name=task,
                subfolder=f"adapters/{task}",
                revision=self._revision,
            )
        self._model = model.to(device).eval()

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
        task = opts.get("task", TASKS[0])
        if task not in TASKS:
            raise InvalidInputError(f"options.task must be one of {TASKS}, got {task!r}")
        dim = opts.get("truncate_dim") or self._dense_dim
        if dim not in TRUNCATE_DIMS:
            raise InvalidInputError(f"options.truncate_dim must be one of {TRUNCATE_DIMS}, got {dim!r}")
        if any(item.text is None for item in items):
            raise InvalidInputError("every item needs a text")

        prefix = "Query: " if is_query else "Document: "
        with self._tokenizer_guard():
            batch = self._tokenizer(
                [prefix + item.text for item in items],
                max_length=self._max_seq_length,
                padding=True,
                truncation=True,
                return_tensors="pt",
            )
        inputs = {key: batch[key].to(self._device) for key in ("input_ids", "attention_mask")}
        self._model.set_adapter(task)
        with torch.inference_mode():
            hidden = self._model(**inputs).last_hidden_state
            last_token = inputs["attention_mask"].sum(dim=1) - 1
            pooled = hidden[torch.arange(len(items), device=hidden.device), last_token]
            dense = functional.normalize(pooled[:, :dim].float(), dim=-1)
        return EncodeOutput(dense=dense.cpu().numpy(), batch_size=len(items), is_query=is_query, dense_dim=dim)
