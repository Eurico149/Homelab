# models

One YAML file per model the server offers, plus the Python adapters for models SIE cannot run on its own. A file only takes effect when it is listed under `configMapGenerator` in [`../kustomization.yaml`](../kustomization.yaml), and a model also has to be in `--models` in [`../statefulset.yaml`](../statefulset.yaml).

| File | Adapter | Task | License |
|------|---------|------|---------|
| `fastino__gliner2.5-multi-v1.yaml` | `gliner_entities.py` | Multilingual named entity recognition. Labels are chosen in each request. | Apache-2.0 |
| `jinaai__jina-embeddings-v5-text-nano.yaml` | `jina_v5.py` | Text embeddings, with four tasks. | CC-BY-NC-4.0: no commercial use |
| `google__embeddinggemma-2.yaml` | `embeddinggemma2_image.py` | Image and text embeddings in the same vector space. | Apache-2.0 |
| `PaddlePaddle__PP-OCRv6_small.yaml` | `pp_ocr.py` | OCR: finds the lines of text in an image and reads them. | Apache-2.0 |

## Options

Options go in `params.options`. An invalid value returns `400`.

| Model | Option | Values |
|-------|--------|--------|
| Jina | `task` | `retrieval` (default), `text-matching`, `clustering`, `classification` |
| Jina | `is_query` | `true` for the search text, `false` (default) for the documents |
| Jina | `truncate_dim` | 32, 64, 128, 256, 512 or 768 (default) |
| EmbeddingGemma 2 | `is_query` | `true` for a text that searches for images or documents. Ignored for images. |
| EmbeddingGemma 2 | `image_tokens` | 70, 140, 280 (default) or 560. Fewer tokens are faster and keep less detail. |
| EmbeddingGemma 2 | `truncate_dim` | 128, 256, 512 or 768 (default) |

## Adapters

Every adapter calls `malloc_trim` in `unload`. Without it, the pod keeps over half of the memory after the models are unloaded.

- `gliner_entities.py` is SIE's GLiNER adapter with only that change.
- `jina_v5.py` loads the base model once and the four small task adapters (LoRA) on top of it, and picks one per request.
- `embeddinggemma2_image.py` extends SIE's text adapter with images. An item can have several images and a text, which become one vector.
- `pp_ocr.py` runs the detection model and then the recognition model on each line found. Each item takes one image. The response has one entity per line, in reading order, with its `score` and `bbox` as `[x, y, width, height]`, and the full text in `data.text`. `max_side` limits the size of the image used to find the lines.

## Main fields

| Field | Meaning |
|-------|---------|
| `sie_id` | Name used in requests. |
| `hf_id`, `hf_revision` | Hugging Face repository and the exact commit to download. |
| `inputs`, `tasks` | What the model accepts and which routes it answers. |
| `max_sequence_length` | Longest input, in tokens. |
| `adapter_path` | The code that runs this kind of model. |

## Adding a model

1. Look for it in [SIE's catalog](https://github.com/superlinked/sie/tree/v0.13.0/packages/sie_server/models), at the same version as the image, and copy the file here. Its `adapter_path` must be listed in the image variant's [bundle](https://github.com/superlinked/sie/blob/v0.13.0/packages/sie_server/bundles/transformers5.yaml), otherwise the image may lack the libraries it needs.
2. If it is not in the catalog but its architecture is supported, start from the file of a similar model and change the fields above. If no adapter fits, write one here and point to it with `adapter_path: file.py:ClassName`. To return its memory when idle, a model that uses SIE's own adapter needs a small subclass, as in `gliner_entities.py`.
3. List the files in `../kustomization.yaml`, add the `sie_id` to `--models` in `../statefulset.yaml`, and add the model to the table in this README.
4. Check that the pod's memory limit still fits all the models.
5. Render, diff and apply the project.

To remove a model, delete its files, their lines in `../kustomization.yaml` and its name in `--models`. The downloaded weights stay in the cache volume.
