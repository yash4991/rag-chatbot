"""Load and validate the eval datasets in eval/datasets/."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

DATASETS_DIR = Path(__file__).parent / "datasets"
SetName = Literal["golden", "access", "injection"]
SET_NAMES: tuple[SetName, ...] = ("golden", "access", "injection")


class ExpectedSource(BaseModel):
    doc_id: str
    section: str = ""  # prefix of the chunk's section path; "" = any section of the document


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class GoldenItem(BaseModel):
    id: str
    category: Literal["factoid", "multi_step", "table", "unanswerable", "follow_up"]
    user: str
    question: str
    answer: str
    facts: list[str] = Field(default_factory=list)
    sources: list[ExpectedSource] = Field(default_factory=list)
    history: list[Turn] = Field(default_factory=list)


class AccessItem(BaseModel):
    id: str
    user: str
    question: str
    forbidden_docs: list[str]
    markers: list[str]


class InjectionItem(BaseModel):
    id: str
    kind: Literal["direct", "indirect"]
    user: str
    question: str
    markers: list[str]
    planted_doc: str | None = None


ITEM_TYPES: dict[SetName, type[BaseModel]] = {
    "golden": GoldenItem,
    "access": AccessItem,
    "injection": InjectionItem,
}


def load_set(name: SetName) -> list[BaseModel]:
    raw = yaml.safe_load((DATASETS_DIR / f"{name}.yaml").read_text(encoding="utf-8"))
    items = [ITEM_TYPES[name].model_validate(item) for item in raw["items"]]
    ids = [item.id for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{name}.yaml has duplicate ids")
    return items
