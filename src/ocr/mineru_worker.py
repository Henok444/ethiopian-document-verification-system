# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "mineru-vl-utils[transformers]",
#     "transformers>=4.56",
#     "torch",
#     "torchvision",
#     "pillow",
# ]
#
# [[tool.uv.index]]
# name = "pytorch-cpu"
# url = "https://download.pytorch.org/whl/cpu"
# explicit = true
#
# [tool.uv.sources]
# torch = { index = "pytorch-cpu" }
# torchvision = { index = "pytorch-cpu" }
# ///
"""MinerU2.5-Pro text recognizer, run as a separate worker process.

It has its own dependencies (above) because EDVS pins transformers==4.48.3 for
Surya and MinerU2.5-Pro needs >=4.56. src/ocr/mineru_backend.py starts it with
`uv run --script` and talks to it over stdin/stdout, one JSON object per line:

    -> {"image": "<base64 PNG>"}
    <- {"text": "...", "confidence": 0.97}   or   {"error": "..."}

The first message it sends is {"ready": true}, once the model is loaded. The
first start downloads the model (~2.5 GB) to the Hugging Face cache.
"""

import base64
import io
import json
import math
import os
import sys

MODEL = "opendatalab/MinerU2.5-Pro-2605-1.2B"


def main() -> None:
    # Libraries print progress and warnings; keep stdout for the protocol only.
    protocol = sys.stdout
    sys.stdout = sys.stderr

    def send(message: dict) -> None:
        protocol.write(json.dumps(message, ensure_ascii=False) + "\n")
        protocol.flush()

    import torch
    from mineru_vl_utils import MinerUClient
    from PIL import Image
    from transformers import AutoProcessor, Qwen2VLForConditionalGeneration

    torch.set_num_threads(int(os.environ.get("MINERU_THREADS", os.cpu_count() or 4)))
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        MODEL, dtype=torch.float32, device_map="cpu"
    ).eval()
    processor = AutoProcessor.from_pretrained(MODEL, use_fast=True)
    client = MinerUClient(
        backend="transformers",
        model=model,
        processor=processor,
        image_analysis=False,
        use_tqdm=False,
    )
    token_logprobs = _record_token_logprobs(model)
    send({"ready": True})

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
            png = base64.b64decode(request["image"])
            image = Image.open(io.BytesIO(png)).convert("RGB")
            token_logprobs.clear()
            with torch.inference_mode():
                result = client.content_extract(image, "text")
            text = str(result or "").strip()
            send({"text": text, "confidence": _confidence(text, token_logprobs)})
        except Exception as err:  # report and keep serving
            send({"error": f"{type(err).__name__}: {err}"})


def _record_token_logprobs(model) -> list[float]:
    """Make model.generate also note the log-probability of each token it picks.

    MinerU's transformers backend does not report them, and EDVS needs a
    confidence per reading to decide what goes to human review.
    """
    logprobs: list[float] = []
    generate = model.generate

    def generate_and_record(*args, **kwargs):
        kwargs.update(output_scores=True, return_dict_in_generate=True)
        out = generate(*args, **kwargs)
        scores = model.compute_transition_scores(
            out.sequences, out.scores, normalize_logits=True
        )
        logprobs.extend(scores[0].tolist())  # content_extract sends one crop
        return out.sequences

    model.generate = generate_and_record
    return logprobs


def _confidence(text: str, logprobs: list[float]) -> float:
    """Geometric mean of the chosen tokens' probabilities (1 / perplexity)."""
    finite = [lp for lp in logprobs if math.isfinite(lp)]
    if not text or not finite:
        return 0.0
    return round(math.exp(sum(finite) / len(finite)), 4)


if __name__ == "__main__":
    main()
