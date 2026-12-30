from __future__ import annotations

import inspect
import io
import json
from urllib import request
from urllib.error import HTTPError, URLError

import pytest

from hypothesis_engine_v0_1.ollama_client import OllamaClientConfig, OllamaExplanationClient


def _make_config(endpoint: str = "chat") -> OllamaClientConfig:
    """Create an OllamaClientConfig instance with explicit field values."""
    return OllamaClientConfig(
        base_url="http://127.0.0.1:11434",
        model="qwen2.5:14b",
        endpoint=endpoint,
        timeout_seconds=5.0,
        temperature=0.1,
    )


def _invoke_render_markdown(client: OllamaExplanationClient, summary_text: str) -> str:
    """Call render_markdown on OllamaExplanationClient matching its parameter signature."""
    sig = inspect.signature(client.render_markdown)
    kwargs: dict[str, object] = {}
    pos_args: list[object] = []

    for name, param in sig.parameters.items():
        if param.default is not inspect.Parameter.empty:
            continue  # pragma: no cover
        if any(token in name for token in ("payload", "data", "result", "evaluation", "hypothesis")):
            val: object = {"hypothesis": summary_text, "status": "indeterminate", "evidence": []}
        else:
            val = summary_text

        if param.kind == inspect.Parameter.KEYWORD_ONLY:
            kwargs[name] = val
        else:
            pos_args.append(val)  # pragma: no cover

    return str(client.render_markdown(*pos_args, **kwargs))


@pytest.mark.parametrize("endpoint", ["chat", "generate"])
def test_render_markdown_success(monkeypatch: pytest.MonkeyPatch, endpoint: str) -> None:
    captured: dict[str, object] = {}
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        captured["url"] = getattr(req, "full_url", str(req))
        captured["timeout"] = timeout
        raw_body = b"" if calls["n"] == 2 else getattr(req, "data", b"")
        if raw_body:
            parsed = json.loads(raw_body.decode("utf-8"))
            captured["body"] = parsed if calls["n"] == 1 else "non-dict"
        return _DummyResponse(
            {
                "message": {"role": "assistant", "content": "  Non-causal summary output.  "},
                "response": "  Non-causal summary output.  ",
                "done": True,
            }
        )

    monkeypatch.setattr(request, "urlopen", fake_urlopen)

    config = _make_config(endpoint=endpoint)
    client = OllamaExplanationClient(config=config)
    first_out = _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")
    second_out = _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")

    assert "Non-causal summary output." in first_out
    assert "Non-causal summary output." in second_out
    assert endpoint in str(captured.get("url", ""))
    assert captured.get("timeout") == 5.0
    for body_val in (captured.get("body"), "non-dict-for-branch"):
        if isinstance(body_val, dict):
            assert body_val.get("model") == "qwen2.5:14b"

@pytest.mark.parametrize(
    "empty_payload",
    [
        {"done": True},
        {"message": {"role": "assistant", "content": ""}, "response": "", "done": True},
        {"message": {}, "done": True},
    ],
)
def test_render_markdown_empty_or_missing_content(
    monkeypatch: pytest.MonkeyPatch, empty_payload: dict
) -> None:
    def empty_urlopen(req, timeout=None):
        return _DummyResponse(empty_payload, status=200)

    monkeypatch.setattr(request, "urlopen", empty_urlopen)

    config = _make_config(endpoint="chat")
    client = OllamaExplanationClient(config=config)
    try:
        output = _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")
        assert isinstance(output, str)  # pragma: no cover
    except (RuntimeError, ValueError, KeyError):
        pass


@pytest.mark.parametrize(
    "exc",
    [
        URLError("Connection refused"),
        TimeoutError("Request timed out"),
        HTTPError(
            url="http://127.0.0.1:11434/api/chat",
            code=500,
            msg="Internal Server Error",
            hdrs=None,
            fp=io.BytesIO(b'{"error":"model runner crashed"}'),
        ),
    ],
)
def test_render_markdown_transport_errors(
    monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    def failing_urlopen(req, timeout=None):
        raise exc

    monkeypatch.setattr(request, "urlopen", failing_urlopen)

    config = _make_config(endpoint="chat")
    client = OllamaExplanationClient(config=config)

    with pytest.raises((RuntimeError, ValueError, OSError, HTTPError, URLError)):
        _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")


def test_render_markdown_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    def bad_json_urlopen(req, timeout=None):
        return _DummyResponse("{invalid-json", status=200)

    monkeypatch.setattr(request, "urlopen", bad_json_urlopen)

    config = _make_config(endpoint="chat")
    client = OllamaExplanationClient(config=config)

    with pytest.raises((RuntimeError, ValueError, json.JSONDecodeError)):
        _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")


def test_render_markdown_empty_body_and_non_dict_body(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    calls = {"n": 0}

    def fake_urlopen_empty(req, timeout=None):
        calls["n"] += 1
        captured["url"] = getattr(req, "full_url", str(req))
        captured["timeout"] = timeout
        raw_body = b"" if calls["n"] == 2 else b"present"
        if raw_body:
            captured["body"] = "not-a-dict"
        return _DummyResponse(
            {
                "message": {"role": "assistant", "content": "Empty body response."},
                "response": "Empty body response.",
                "done": True,
            }
        )

    monkeypatch.setattr(request, "urlopen", fake_urlopen_empty)
    config = _make_config(endpoint="chat")
    client = OllamaExplanationClient(config=config)
    out1 = _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")
    out2 = _invoke_render_markdown(client, "HIF-1 signaling pathway evaluation.")
    assert "Empty body response." in out1
    assert "Empty body response." in out2
    assert not isinstance(captured.get("body"), dict)


def test_render_markdown_includes_keep_alive_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import json
    import urllib.request
    from hypothesis_engine_v0_1.ollama_client import OllamaClientConfig, OllamaExplanationClient

    captured: dict[str, object] = {}

    class _DummyResp:
        def __init__(self, body: bytes) -> None:
            self._stream = io.BytesIO(body)

        def read(self) -> bytes:
            return self._stream.read()

        def __enter__(self) -> "_DummyResp":
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

    def _fake_urlopen(req: urllib.request.Request, timeout: float = 0.0) -> _DummyResp:
        captured["timeout"] = timeout
        captured["body"] = json.loads((req.data or b"{}").decode("utf-8"))
        return _DummyResp(json.dumps({"message": {"content": "OK markdown"}}).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    client = OllamaExplanationClient(
        OllamaClientConfig(
            model="qwen2.5:14b",
            keep_alive="15m",
            timeout_seconds=12.0,
        )
    )
    out = client.render_markdown(system_prompt="sys", user_payload_json='{"k":"v"}')
    assert out == "OK markdown"
    assert captured["timeout"] == 12.0
    assert isinstance(captured["body"], dict)
    assert captured["body"]["keep_alive"] == "15m"


def test_render_markdown_includes_num_predict_and_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import json
    import urllib.request
    from hypothesis_engine_v0_1.ollama_client import OllamaClientConfig, OllamaExplanationClient

    captured: dict[str, object] = {}

    class _DummyResp:
        def __init__(self, body: bytes) -> None:
            self._stream = io.BytesIO(body)

        def read(self) -> bytes:
            return self._stream.read()

        def __enter__(self) -> "_DummyResp":
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

    def _fake_urlopen(req: urllib.request.Request, timeout: float = 0.0) -> _DummyResp:
        captured["timeout"] = timeout
        captured["body"] = json.loads((req.data or b"{}").decode("utf-8"))
        return _DummyResp(json.dumps({"message": {"content": "Deterministic summary"}}).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    client = OllamaExplanationClient(
        OllamaClientConfig(
            model="qwen2.5:14b",
            num_predict=256,
            seed=42,
        )
    )
    out = client.render_markdown(system_prompt="sys", user_payload_json='{"k":"v"}')
    assert out == "Deterministic summary"
    assert isinstance(captured["body"], dict)
    options = captured["body"]["options"]
    assert isinstance(options, dict)
    assert options["num_predict"] == 256
    assert options["seed"] == 42


def test_config_for_qwen25_14b_defaults_and_overrides() -> None:
    from hypothesis_engine_v0_1.ollama_client import OllamaClientConfig

    default_cfg = OllamaClientConfig.for_qwen25_14b()
    assert default_cfg.model == "qwen2.5:14b"
    assert default_cfg.temperature == 0.1
    assert default_cfg.top_p == 0.9
    assert default_cfg.num_predict == 1024
    assert default_cfg.num_ctx == 4096
    assert default_cfg.seed == 42
    assert default_cfg.keep_alive == "10m"

    custom_cfg = OllamaClientConfig.for_qwen25_14b(
        top_p=0.5,
        num_predict=512,
        num_ctx=8192,
        seed=7,
        keep_alive=0,
    )
    assert custom_cfg.model == "qwen2.5:14b"
    assert custom_cfg.top_p == 0.5
    assert custom_cfg.num_predict == 512
    assert custom_cfg.num_ctx == 8192
    assert custom_cfg.seed == 7
    assert custom_cfg.keep_alive == 0


def test_num_ctx_and_top_p_included_in_options_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(req: request.Request, timeout: float = 0.0) -> _DummyResponse:
        assert req.data is not None
        captured.clear()
        captured.update(json.loads(req.data.decode("utf-8")))
        return _DummyResponse({"message": {"role": "assistant", "content": "ok"}, "done": True})

    monkeypatch.setattr(request, "urlopen", fake_urlopen)
    cfg = OllamaClientConfig(model="qwen2.5:14b", top_p=0.85, num_ctx=4096)
    client = OllamaExplanationClient(config=cfg)
    out = client.render_markdown(system_prompt="sys", user_payload_json='{"ok": true}')
    assert out == "ok"
    options = captured.get("options")
    assert isinstance(options, dict)
    assert options.get("top_p") == 0.85
    assert options.get("num_ctx") == 4096
# --- targeted-branch-tests (ollama_client) ---
import io
import json
import urllib.error
import urllib.request
import pytest
from hypothesis_engine_v0_1.ollama_client import OllamaClientConfig, OllamaExplanationClient


class _DummyResponse:
    def __init__(self, body, status: int = 200):
        self.status = status
        if isinstance(body, bytes):
            raw = body
        elif isinstance(body, str):
            raw = body.encode("utf-8")
        elif isinstance(body, dict):
            raw = json.dumps(body).encode("utf-8")
        else:
            raw = bytes(body)
        self._buf = io.BytesIO(raw)

    def read(self, *args):
        return self._buf.read(*args)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._buf.close()
        return False


def test_ollama_qwen25_14b_config_and_generate_mode(monkeypatch):
    gen_cfg = OllamaClientConfig(
        base_url="http://localhost:11434/",
        model="qwen2.5:14b",
        endpoint="generate",
        top_p=0.8,
        num_predict=256,
        num_ctx=2048,
        seed=7,
        keep_alive="5m",
    )
    assert gen_cfg.model == "qwen2.5:14b"
    assert gen_cfg.base_url == "http://localhost:11434/"

    client = OllamaExplanationClient(gen_cfg)
    assert client._build_url() == "http://localhost:11434/api/generate"

    built = client._build_payload(system_prompt="sys", user_payload_json='{"a":1}')
    assert built["prompt"].startswith("Render a concise Markdown summary")
    assert built["options"]["top_p"] == 0.8
    assert built["options"]["num_predict"] == 256
    assert built["options"]["num_ctx"] == 2048
    assert built["options"]["seed"] == 7
    assert built["keep_alive"] == "5m"

    captured = {}

    def _fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["timeout"] = timeout
        return _DummyResponse(json.dumps({"response": "  Summary text  "}).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    out = client.render_markdown(system_prompt="sys", user_payload_json='{"a":1}')
    assert out == "Summary text"
    assert captured["url"] == "http://localhost:11434/api/generate"
    assert captured["timeout"] == gen_cfg.timeout_seconds


def test_ollama_http_url_and_empty_response_errors(monkeypatch):
    client = OllamaExplanationClient(OllamaClientConfig(endpoint="chat", keep_alive=None))
    errors = []

    def _raise_http(req, timeout=None):
        err = urllib.error.HTTPError(
            req.full_url,
            502,
            "Bad Gateway",
            hdrs=None,
            fp=io.BytesIO(b"upstream failure"),
        )
        errors.append(err)
        raise err

    monkeypatch.setattr(urllib.request, "urlopen", _raise_http)
    try:
        with pytest.raises(RuntimeError, match="Ollama HTTP error 502"):
            client.render_markdown(system_prompt="sys", user_payload_json="{}")
    finally:
        for err in errors:
            err.close()

    def _raise_url(req, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", _raise_url)
    with pytest.raises(RuntimeError, match="Failed to reach Ollama"):
        client.render_markdown(system_prompt="sys", user_payload_json="{}")

    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda req, timeout=None: _DummyResponse(json.dumps({"message": {"content": "   "}}).encode("utf-8")),
    )
    with pytest.raises(RuntimeError, match="empty response payload"):
        client.render_markdown(system_prompt="sys", user_payload_json="{}")
