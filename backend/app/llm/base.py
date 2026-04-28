from abc import ABC, abstractmethod


class LLMServiceError(Exception):
    pass


class LLMService(ABC):
    @abstractmethod
    def generate_answer(self, system_prompt: str, user_prompt: str) -> str:
        raise NotImplementedError
