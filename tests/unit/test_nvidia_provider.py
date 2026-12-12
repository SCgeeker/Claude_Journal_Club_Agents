# -*- coding: utf-8 -*-
"""NVIDIA NIM provider 測試（spec: provider-setup — NVIDIA 生成與任務分流）"""

import pytest

import claude_lit.generators.slide_maker as sm_mod
from claude_lit.generators import SlideMaker


@pytest.fixture
def nvidia_maker(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-realLookingKey")
    maker = SlideMaker(llm_provider="nvidia")
    maker.model_monitor = None  # 避免測試寫入使用量檔
    return maker


def _fake_resp(message):
    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": message}]}
    return FakeResp()


class TestCallNvidia:
    def test_endpoint_and_bearer_auth(self, nvidia_maker, monkeypatch):
        captured = {}

        def fake_post(url, headers=None, json=None, timeout=None):
            captured["url"] = url
            captured["headers"] = headers or {}
            captured["body"] = json or {}
            return _fake_resp({"content": "生成內容"})

        monkeypatch.setattr(sm_mod.requests, "post", fake_post)

        result = nvidia_maker.call_nvidia("prompt", model="meta/llama-3.1-8b-instruct")
        assert result == "生成內容"
        assert "integrate.api.nvidia.com" in captured["url"]
        assert captured["headers"]["Authorization"] == "Bearer nvapi-realLookingKey"
        assert captured["body"]["model"] == "meta/llama-3.1-8b-instruct"

    def test_missing_key_raises(self, monkeypatch):
        monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
        maker = SlideMaker(llm_provider="anthropic")  # 任意可初始化的 provider
        with pytest.raises(ValueError, match="NVIDIA_API_KEY"):
            maker.call_nvidia("prompt", model="meta/llama-3.1-8b-instruct")

    def test_content_preferred_over_reasoning(self, nvidia_maker, monkeypatch):
        """content 有值時優先用 content（不混入 reasoning 思考過程）"""
        monkeypatch.setattr(
            sm_mod.requests, "post",
            lambda *a, **k: _fake_resp({"content": "最終答案", "reasoning_content": "思考過程"}),
        )
        assert nvidia_maker.call_nvidia("p", model="m") == "最終答案"

    def test_reasoning_fallback_when_content_empty(self, nvidia_maker, monkeypatch):
        """reasoning 模型 content 為空時 fallback reasoning_content（避免 NoneType 崩潰）"""
        monkeypatch.setattr(
            sm_mod.requests, "post",
            lambda *a, **k: _fake_resp({"content": None, "reasoning_content": "推理型答案"}),
        )
        assert nvidia_maker.call_nvidia("p", model="m") == "推理型答案"

    def test_reasoning_fallback_when_content_blank_string(self, nvidia_maker, monkeypatch):
        monkeypatch.setattr(
            sm_mod.requests, "post",
            lambda *a, **k: _fake_resp({"content": "  ", "reasoning_content": "推理型答案"}),
        )
        assert nvidia_maker.call_nvidia("p", model="m") == "推理型答案"

    def test_both_empty_raises(self, nvidia_maker, monkeypatch):
        monkeypatch.setattr(
            sm_mod.requests, "post",
            lambda *a, **k: _fake_resp({"content": None, "reasoning_content": None}),
        )
        with pytest.raises(RuntimeError):
            nvidia_maker.call_nvidia("p", model="m")

    def test_retired_model_error_names_model_and_fix(self, nvidia_maker, monkeypatch):
        """410：說明哪個模型停用、如何改用其他模型"""
        resp = sm_mod.requests.Response()
        resp.status_code = 410
        resp.url = "https://integrate.api.nvidia.com/v1/chat/completions"
        monkeypatch.setattr(sm_mod.requests, "post", lambda *a, **k: resp)
        with pytest.raises(RuntimeError) as e:
            nvidia_maker.call_nvidia("p", model="old/model")
        assert "old/model" in str(e.value)
        assert "停用" in str(e.value)
        assert "--model" in str(e.value)


class TestNvidiaDefaultModel:
    # 2026-12-13 實測可用；llama-3.1-8b、nemotron-3-super 等舊模型均已 410。
    # 可經 NVIDIA_SLIDES_MODEL / NVIDIA_ZETTEL_MODEL 覆寫
    _DEFAULT = "nvidia/nemotron-3-ultra-550b-a55b"

    def test_slides_default(self):
        assert sm_mod._nvidia_default_model("slides") == self._DEFAULT

    def test_zettel_default(self):
        assert sm_mod._nvidia_default_model("zettelkasten") == self._DEFAULT

    def test_none_falls_back_to_slides(self):
        assert sm_mod._nvidia_default_model(None) == self._DEFAULT

    def test_no_dead_models_referenced(self):
        """預設不得再指向已失效的模型"""
        for tt in ("slides", "zettelkasten", None):
            m = sm_mod._nvidia_default_model(tt)
            assert m not in (
                "meta/llama-3.1-8b-instruct",
                "nvidia/nemotron-3-super-120b-a12b",
                "nvidia/llama-3.1-nemotron-ultra-253b-v1",
                "qwen/qwen3-next-80b-a3b-thinking",
            )

    def test_guide_and_setup_check_share_default(self):
        """設定檢查與 guide 用同一個預設模型，換模型時只改一處"""
        from claude_lit.api import guide, providers
        assert guide._NVIDIA_GUIDE_MODEL == self._DEFAULT
        assert providers.DEFAULT_NVIDIA_TEST_MODEL == self._DEFAULT

    def test_slides_env_override(self, monkeypatch):
        monkeypatch.setenv("NVIDIA_SLIDES_MODEL", "nvidia/nemotron-3-super-120b-a12b")
        assert sm_mod._nvidia_default_model("slides") == "nvidia/nemotron-3-super-120b-a12b"

    def test_zettel_env_override(self, monkeypatch):
        monkeypatch.setenv("NVIDIA_ZETTEL_MODEL", "custom/model-x")
        assert sm_mod._nvidia_default_model("zettelkasten") == "custom/model-x"


class TestTaskRouting:
    def _run(self, maker, monkeypatch, task_type, model=None):
        captured = {}
        monkeypatch.setattr(
            maker, "call_nvidia",
            lambda prompt, m, timeout=300, max_tokens=4096: captured.update(model=m) or "out",
        )
        monkeypatch.setattr(maker, "_detect_available_providers", lambda: ["nvidia"])
        result, provider = maker.call_llm("prompt", task_type=task_type, model=model)
        assert provider == "nvidia"
        return captured["model"]

    def test_slides_routes_to_default(self, nvidia_maker, monkeypatch):
        assert self._run(nvidia_maker, monkeypatch, "slides") == "nvidia/nemotron-3-ultra-550b-a55b"

    def test_zettel_routes_to_default(self, nvidia_maker, monkeypatch):
        assert self._run(nvidia_maker, monkeypatch, "zettelkasten") == "nvidia/nemotron-3-ultra-550b-a55b"

    def test_explicit_model_overrides_routing(self, nvidia_maker, monkeypatch):
        assert self._run(nvidia_maker, monkeypatch, "slides", model="nvidia/nemotron-3-super-120b-a12b") == \
            "nvidia/nemotron-3-super-120b-a12b"


class TestDetectNvidia:
    def test_nvidia_detected_when_key_set(self, monkeypatch):
        monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-key")
        maker = SlideMaker(llm_provider="nvidia")
        assert "nvidia" in maker._detect_available_providers()

    def test_nvidia_absent_when_key_unset(self, monkeypatch):
        monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
        maker = SlideMaker(llm_provider="anthropic")
        assert "nvidia" not in maker._detect_available_providers()


class TestFallbackErrors:
    """全部供應商都失敗時，列出每個供應商各自的錯誤（不只最後一個）"""

    @staticmethod
    def _fail(message):
        def call(*a, **k):
            raise RuntimeError(message)
        return call

    def test_all_errors_listed_in_order(self, nvidia_maker, monkeypatch):
        monkeypatch.setattr(nvidia_maker, "_detect_available_providers", lambda: ["google", "nvidia"])
        monkeypatch.setattr(nvidia_maker, "call_google", self._fail("429 額度用盡"))
        monkeypatch.setattr(nvidia_maker, "call_nvidia", self._fail("410 模型已停用"))
        with pytest.raises(RuntimeError) as e:
            nvidia_maker.call_llm("p", provider="google", task_type="slides")
        msg = str(e.value)
        assert "429 額度用盡" in msg and "410 模型已停用" in msg
        assert msg.index("google") < msg.index("429 額度用盡") < msg.index("nvidia") < msg.index("410 模型已停用")

    def test_long_error_is_shortened(self, nvidia_maker, monkeypatch):
        """單一供應商的超長錯誤不得淹沒其他供應商的訊息"""
        monkeypatch.setattr(nvidia_maker, "_detect_available_providers", lambda: ["google", "nvidia"])
        monkeypatch.setattr(nvidia_maker, "call_google", self._fail("429 " + "x" * 5000))
        monkeypatch.setattr(nvidia_maker, "call_nvidia", self._fail("410 模型已停用"))
        with pytest.raises(RuntimeError) as e:
            nvidia_maker.call_llm("p", provider="google", task_type="slides")
        assert "429" in str(e.value) and "410 模型已停用" in str(e.value)
        assert len(str(e.value)) < 1000
