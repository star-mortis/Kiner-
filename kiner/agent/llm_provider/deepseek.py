from collections.abc import Generator

import httpx
from openai import APIError, APITimeoutError, OpenAI

from kiner.agent.llm_provider.base import BaseLLM
from kiner.config.settings import DEEPSEEK_API_KEY

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_TIMEOUT = 120.0


class DeepSeekProvider(BaseLLM):
    """DeepSeek 模型接入，支持流式对话生成。"""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        if not DEEPSEEK_API_KEY:
            raise ValueError("DEEPSEEK_API_KEY 未设置，请在 .env 文件中配置")
        self._model_name = model_name
        self._client = OpenAI(
            api_key=DEEPSEEK_API_KEY,
            base_url=base_url,
            timeout=httpx.Timeout(timeout=timeout, connect=10.0),
        )

    def _build_messages(
        self, prompt: str, system_prompt: str
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        messages = self._build_messages(prompt, system_prompt)
        try:
            response = self._client.chat.completions.create(
                model=self._model_name,
                messages=messages,
                stream=False,
            )
            return response.choices[0].message.content or ""
        except APITimeoutError:
            raise RuntimeError(
                "DeepSeek API 请求超时，请检查网络连接或稍后重试"
            )
        except APIError as e:
            raise RuntimeError(
                f"DeepSeek API 错误 [{getattr(e, 'status_code', '?')}]: {e}"
            ) from e
        except Exception as e:
            raise RuntimeError(
                f"DeepSeek API 调用失败 (网络/SSL 问题?): {e}"
            ) from e

    def generate_stream(
        self, prompt: str, system_prompt: str = ""
    ) -> Generator[str, None, None]:
        messages = self._build_messages(prompt, system_prompt)
        try:
            stream = self._client.chat.completions.create(
                model=self._model_name,
                messages=messages,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield delta.content
        except APITimeoutError:
            raise RuntimeError(
                "DeepSeek 流式请求超时，请检查网络连接或稍后重试"
            )
        except APIError as e:
            raise RuntimeError(
                f"DeepSeek API 错误 [{getattr(e, 'status_code', '?')}]: {e}"
            ) from e
        except Exception as e:
            raise RuntimeError(
                f"DeepSeek 流式调用失败 (网络/SSL 问题?): {e}"
            ) from e
