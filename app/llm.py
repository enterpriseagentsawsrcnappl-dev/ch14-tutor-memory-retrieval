"""Answer and misconception adapters. The agent only needs these methods, so tests run offline.

OfflineModel answers from the top retrieved passage (no invention) and flags misconception phrasing with rules.
BedrockModel asks a Bedrock model to answer from the passages only, when TUTOR_MODEL_PROVIDER=bedrock.
It needs AWS credentials and is not used in tests.
"""

from __future__ import annotations

import re
from typing import Any, Protocol

from app.config import Settings

MISCONCEPTION_MARKERS = ("i think", "i thought", "i believe", "always", "never", "is it true that", "so does that mean")


class AnswerModel(Protocol):
    name: str

    def answer(self, question: str, passages: list[dict[str, Any]]) -> str: ...
    def misconception(self, question: str) -> bool: ...


class OfflineModel:
    name = "offline-extractive-v1"

    def answer(self, question: str, passages: list[dict[str, Any]]) -> str:
        first_sentence = re.split(r"(?<=[.!?])\s+", passages[0]["text"])[0]
        return first_sentence

    def misconception(self, question: str) -> bool:
        text = question.lower()
        return any(marker in text for marker in MISCONCEPTION_MARKERS)


class BedrockModel:
    """Answers from the passages through the Bedrock Converse API. Needs AWS credentials; not used in tests."""

    name = "bedrock"

    def __init__(self, settings: Settings) -> None:
        import boto3

        self._client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
        self._model_id = settings.bedrock_model_id

    def answer(self, question: str, passages: list[dict[str, Any]]) -> str:
        context = "\n".join(f"[{p['id']}] {p['text']}" for p in passages)
        resp = self._client.converse(
            modelId=self._model_id,
            messages=[{"role": "user", "content": [{"text":
                f"Answer the learner using only these passages and cite the passage id in brackets.\n\n"
                f"{context}\n\nQuestion: {question}"}]}],
            inferenceConfig={"maxTokens": 200, "temperature": 0},
        )
        return resp["output"]["message"]["content"][0]["text"].strip()

    def misconception(self, question: str) -> bool:
        return any(marker in question.lower() for marker in MISCONCEPTION_MARKERS)


def build_model(settings: Settings) -> AnswerModel:
    if settings.model_provider == "bedrock":
        return BedrockModel(settings)
    return OfflineModel()
