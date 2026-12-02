import importlib
import sys
from types import SimpleNamespace


def _load_embedding_module(monkeypatch):
    class FakeFlagModel:
        def __init__(self, model_name, use_fp16=False):
            self.model_name = model_name
            self.use_fp16 = use_fp16

    monkeypatch.setitem(sys.modules, "FlagEmbedding", SimpleNamespace(BGEM3FlagModel=FakeFlagModel))
    embedding = importlib.import_module("game_semantic.embedding")
    return importlib.reload(embedding)


def test_embedder_prefers_local_hf_snapshot(monkeypatch):
    embedding = _load_embedding_module(monkeypatch)
    snapshot_calls = []
    model_calls = []

    def fake_snapshot_download(*, repo_id, local_files_only=False):
        snapshot_calls.append((repo_id, local_files_only))
        return "/cache/models--BAAI--bge-m3/snapshots/abc123"

    class FakeModel:
        def __init__(self, model_name, use_fp16=False):
            model_calls.append((model_name, use_fp16))

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        SimpleNamespace(snapshot_download=fake_snapshot_download),
    )
    monkeypatch.setattr(embedding, "BGEM3FlagModel", FakeModel)

    embedding.BgeM3Embedder("BAAI/bge-m3", use_fp16=True)

    assert snapshot_calls == [("BAAI/bge-m3", True)]
    assert model_calls == [("/cache/models--BAAI--bge-m3/snapshots/abc123", True)]


def test_embedder_falls_back_to_hub_when_cache_misses(monkeypatch):
    embedding = _load_embedding_module(monkeypatch)
    model_calls = []

    def fake_snapshot_download(*, repo_id, local_files_only=False):
        raise FileNotFoundError(repo_id)

    class FakeModel:
        def __init__(self, model_name, use_fp16=False):
            model_calls.append((model_name, use_fp16))

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        SimpleNamespace(snapshot_download=fake_snapshot_download),
    )
    monkeypatch.setattr(embedding, "BGEM3FlagModel", FakeModel)

    embedding.BgeM3Embedder("BAAI/bge-m3", use_fp16=False)

    assert model_calls == [("BAAI/bge-m3", False)]


def test_embedder_falls_back_when_cached_snapshot_fails_to_load(monkeypatch):
    embedding = _load_embedding_module(monkeypatch)
    model_calls = []

    def fake_snapshot_download(*, repo_id, local_files_only=False):
        return "/cache/models--BAAI--bge-m3/snapshots/partial"

    class FakeModel:
        def __init__(self, model_name, use_fp16=False):
            model_calls.append((model_name, use_fp16))
            if model_name.startswith("/cache/"):
                raise OSError("missing weights")

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        SimpleNamespace(snapshot_download=fake_snapshot_download),
    )
    monkeypatch.setattr(embedding, "BGEM3FlagModel", FakeModel)

    embedding.BgeM3Embedder("BAAI/bge-m3", use_fp16=False)

    assert model_calls == [
        ("/cache/models--BAAI--bge-m3/snapshots/partial", False),
        ("BAAI/bge-m3", False),
    ]


def test_embedder_skips_hf_cache_lookup_for_local_path(monkeypatch, tmp_path):
    embedding = _load_embedding_module(monkeypatch)
    model_dir = tmp_path / "local-bge-m3"
    model_dir.mkdir()
    snapshot_called = False
    model_calls = []

    def fake_snapshot_download(**_kwargs):
        nonlocal snapshot_called
        snapshot_called = True
        return "/should/not/be/used"

    class FakeModel:
        def __init__(self, model_name, use_fp16=False):
            model_calls.append((model_name, use_fp16))

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        SimpleNamespace(snapshot_download=fake_snapshot_download),
    )
    monkeypatch.setattr(embedding, "BGEM3FlagModel", FakeModel)

    embedding.BgeM3Embedder(str(model_dir), use_fp16=False)

    assert snapshot_called is False
    assert model_calls == [(str(model_dir), False)]
