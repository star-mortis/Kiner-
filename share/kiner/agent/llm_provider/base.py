from abc import ABC, abstractmethod
from collections.abc import Generator


class BaseLLM(ABC):
    """LLM 接入的抽象基类。所有厂商接入均须实现此接口。"""

    @abstractmethod
    def generate(self, prompt: str, system_prompt: str = "") -> str:
        """非流式生成回复，返回完整文本。"""
        ...

    @abstractmethod
    def generate_stream(
        self, prompt: str, system_prompt: str = ""
    ) -> Generator[str, None, None]:
        """流式生成回复，逐块产出 token。"""
        ...
