from __future__ import annotations

import socket
import warnings
from collections.abc import Generator

warnings.filterwarnings("ignore", category=FutureWarning)

import google.generativeai as genai  # noqa: E402

from kiner.agent.llm_provider.base import BaseLLM
from kiner.config.settings import GEMINI_API_KEY

_API_TIMEOUT = 10  # seconds


def _call_with_timeout(model: genai.GenerativeModel, prompt: str) -> str:
    """Call ``model.generate_content`` with a 10 s timeout.

    The google-generativeai SDK v0.3+ supports ``request_options``.
    Older installs fall back to a global socket timeout, which is
    coarse but prevents indefinite hangs.
    """
    try:
        response = model.generate_content(
            prompt,
            request_options={"timeout": _API_TIMEOUT},
        )
    except TypeError:
        old = socket.getdefaulttimeout()
        socket.setdefaulttimeout(_API_TIMEOUT)
        try:
            response = model.generate_content(prompt)
        finally:
            socket.setdefaulttimeout(old)
    return response.text or ""


class GeminiProvider(BaseLLM):
    """Google Gemini 模型接入，主要用于快速意图蒸馏。"""

    def __init__(self, model_name: str = "gemini-2.5-flash") -> None:
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY 未设置，请在 .env 文件中配置")
        genai.configure(api_key=GEMINI_API_KEY)
        self._model_name = model_name

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        model = genai.GenerativeModel(
            model_name=self._model_name,
            system_instruction=system_prompt or None,
        )
        try:
            return _call_with_timeout(model, prompt)
        except genai.types.generation_types.StopCandidateException:
            raise RuntimeError("Gemini 生成被安全策略拦截")
        except Exception as e:
            raise RuntimeError(f"Gemini API 调用失败: {e}") from e

    def generate_stream(
        self, prompt: str, system_prompt: str = ""
    ) -> Generator[str, None, None]:
        model = genai.GenerativeModel(
            model_name=self._model_name,
            system_instruction=system_prompt or None,
        )
        try:
            response = model.generate_content(prompt, stream=True)
            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except genai.types.generation_types.StopCandidateException:
            raise RuntimeError("Gemini 生成被安全策略拦截")
        except Exception as e:
            raise RuntimeError(f"Gemini 流式调用失败: {e}") from e
