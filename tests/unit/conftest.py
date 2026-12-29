import pytest

from app.agent import TutorAgent
from app.config import Settings
from app.llm import OfflineModel
from app.seed import seed
from app.store import MemoryStore


class FakeClock:
    def __init__(self, now: float = 1_000_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def store():
    s = MemoryStore()
    seed(s)
    return s


@pytest.fixture
def settings():
    return Settings(model_provider="offline", retrieval_k=5)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def agent(store, settings, clock):
    return TutorAgent(store, OfflineModel(), settings, clock=clock)
