import importlib
import sys
from types import SimpleNamespace

import numpy as np

from game_semantic.config import Config


def _load_search_cli(monkeypatch):
    monkeypatch.setitem(sys.modules, "FlagEmbedding", SimpleNamespace(BGEM3FlagModel=object))
    monkeypatch.setitem(sys.modules, "meilisearch", SimpleNamespace(Client=object))
    module = importlib.import_module("game_semantic.search_cli")
    return importlib.reload(module)


def test_interactive_search_skips_empty_lines_and_exits_on_eof(monkeypatch, capsys):
    search_cli = _load_search_cli(monkeypatch)
    encoded_queries = []
    searched_vectors = []

    class FakeIndex:
        def __init__(self, **_kwargs):
            pass

        def search_by_vector(self, query_vec, limit=10):
            searched_vectors.append((query_vec, limit))
            return [{"name": "Clannad"}]

    class FakeEmbedder:
        def encode_dense(self, texts, batch_size=1, max_length=128):
            encoded_queries.append(list(texts))
            return np.array([[0.5, 0.25]], dtype=np.float32)

    inputs = iter(["", "   \t  ", "Clannad"])

    def fake_input(_prompt=""):
        try:
            return next(inputs)
        except StopIteration as exc:
            raise EOFError from exc

    monkeypatch.setattr(search_cli, "MeiliGameIndex", FakeIndex)
    monkeypatch.setattr(search_cli, "get_cached_bge_m3", lambda _name, _fp16: FakeEmbedder())
    monkeypatch.setattr("builtins.input", fake_input)

    search_cli.interactive_search(Config(top_k=5))

    out = capsys.readouterr().out
    assert encoded_queries == [["Clannad"]]
    assert searched_vectors == [([0.5, 0.25], 5)]
    assert "空行，退出" not in out
    assert "再见～" in out


def test_interactive_search_exits_cleanly_on_keyboard_interrupt(monkeypatch, capsys):
    search_cli = _load_search_cli(monkeypatch)
    searched = False

    class FakeIndex:
        def __init__(self, **_kwargs):
            pass

        def search_by_vector(self, _query_vec, limit=10):
            nonlocal searched
            searched = True
            return []

    class FakeEmbedder:
        def encode_dense(self, texts, batch_size=1, max_length=128):
            raise KeyboardInterrupt

    inputs = iter(["", "zelda"])

    monkeypatch.setattr(search_cli, "MeiliGameIndex", FakeIndex)
    monkeypatch.setattr(search_cli, "get_cached_bge_m3", lambda _name, _fp16: FakeEmbedder())
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))

    search_cli.interactive_search(Config())

    out = capsys.readouterr().out
    assert searched is False
    assert "再见～" in out
