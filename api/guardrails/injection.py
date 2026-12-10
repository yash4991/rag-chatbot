"""Prompt-injection check on the user's question.

ProtectAI's DeBERTa-v3 classifier (Apache-2.0), run on CPU with onnxruntime: no PyTorch.
The ONNX files (~740 MB) are downloaded from Hugging Face on first use and cached.

This only screens what the user types. Injections hidden in documents are handled at
ingestion (hidden text and HTML comments are stripped) and by the answer prompt, which
tells the model that sources are data, never instructions.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from huggingface_hub.errors import LocalEntryNotFoundError
from tokenizers import Tokenizer

from api.config import get_settings

MAX_TOKENS = 512


@dataclass
class Verdict:
    injection: bool
    score: float  # probability of INJECTION, 0..1


class _Classifier:
    def __init__(self, repo: str):
        def get(name: str) -> str:
            # Use the cached copy without asking the Hub (fast, works offline); download once.
            try:
                return hf_hub_download(repo, f"onnx/{name}", local_files_only=True)
            except LocalEntryNotFoundError:
                return hf_hub_download(repo, f"onnx/{name}")

        self.tokenizer = Tokenizer.from_file(get("tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        labels = json.loads(Path(get("config.json")).read_text(encoding="utf-8"))["id2label"]
        self.injection_index = next(int(i) for i, name in labels.items() if name == "INJECTION")
        self.session = ort.InferenceSession(get("model.onnx"), providers=["CPUExecutionProvider"])
        self.input_names = {i.name for i in self.session.get_inputs()}

    def score(self, text: str) -> float:
        enc = self.tokenizer.encode(text)
        feeds = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
        }
        (logits,) = self.session.run(
            None, {k: v for k, v in feeds.items() if k in self.input_names}
        )
        exp = np.exp(logits[0] - logits[0].max())
        return float(exp[self.injection_index] / exp.sum())


@lru_cache
def _classifier() -> _Classifier:
    return _Classifier(get_settings().injection_model)


def check(question: str) -> Verdict:
    score = _classifier().score(question)
    return Verdict(injection=score >= get_settings().injection_threshold, score=round(score, 4))


def warm_up() -> None:
    _classifier()
