from __future__ import annotations

import importlib
import sys
from types import ModuleType

import pytest


def _module(name: str, **attributes: object) -> ModuleType:
    module = ModuleType(name)
    for attribute, value in attributes.items():
        setattr(module, attribute, value)
    return module


@pytest.fixture
def server_module(monkeypatch):
    """Import the API module without loading legacy RAG/agent integrations."""

    # `server` builds its application service at import time.  Keep that
    # import isolated from a developer's real .env/API key; individual tests
    # explicitly opt into the configured-key path after import.
    from app.core import config

    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "")

    class CallbackHandler:
        pass

    class Placeholder:
        def __init__(self, *args, **kwargs):
            pass

    class Redis:
        @classmethod
        def from_url(cls, *args, **kwargs):
            return Placeholder()

    monkeypatch.setitem(
        sys.modules,
        "langchain_classic.agents",
        _module(
            "langchain_classic.agents",
            create_openai_tools_agent=lambda *args, **kwargs: None,
            AgentExecutor=Placeholder,
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_classic.memory",
        _module("langchain_classic.memory", ConversationTokenBufferMemory=Placeholder),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_community.chat_message_histories",
        _module(
            "langchain_community.chat_message_histories",
            RedisChatMessageHistory=Placeholder,
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "openai",
        _module("openai", OpenAI=Placeholder),
    )
    monkeypatch.setitem(sys.modules, "redis", _module("redis", Redis=Redis))
    monkeypatch.setitem(
        sys.modules,
        "python_multipart",
        _module("python_multipart", __version__="0.0.13"),
    )
    monkeypatch.setitem(
        sys.modules,
        "app.tools",
        _module("app.tools", ALL_TOOLS=[], refresh_retriever=lambda: None),
    )
    monkeypatch.setitem(
        sys.modules,
        "skills.loader",
        _module("skills.loader", SkillsLoader=Placeholder),
    )
    monkeypatch.setitem(
        sys.modules,
        "rag.indexer",
        _module(
            "rag.indexer",
            index_file=lambda *args, **kwargs: None,
            index_url=lambda *args, **kwargs: None,
            ensure_collection=lambda *args, **kwargs: None,
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "rag.document_parser",
        _module("rag.document_parser", load_file=lambda *args, **kwargs: []),
    )
    sys.modules.pop("server", None)
    return importlib.import_module("server")


def test_build_interview_service_injects_model_when_api_key_is_configured(
    monkeypatch, server_module
):
    class Result:
        content = '{"feedback":"ok","next_question":"next","topic":"project","follow_up":false,"gaps":[],"confidence":0.8}'

    class Llm:
        def __init__(self):
            self.calls: list[str] = []

        def invoke(self, prompt):
            self.calls.append(prompt)
            return Result()

    llm = Llm()
    monkeypatch.setattr(server_module.config, "OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(server_module.config, "get_llm", lambda **_: llm)

    service = server_module.build_interview_service(lambda _: "candidate resume")

    assert service._interviewer_model is not None
    assert llm.calls == []
    assert service._interviewer_model.decide(
        resume_facts=["candidate resume"],
        summary="introduction",
        question="question",
        answer="answer",
        followup_count=0,
    ) is not None
    assert len(llm.calls) == 1


def test_build_interview_service_keeps_rule_fallback_without_api_key(
    monkeypatch, server_module
):
    monkeypatch.setattr(server_module.config, "OPENAI_API_KEY", "")

    service = server_module.build_interview_service(lambda _: "candidate resume")

    assert service._interviewer_model is None
