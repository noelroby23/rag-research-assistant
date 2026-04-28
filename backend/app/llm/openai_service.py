from app.core.config import settings
from app.llm.base import LLMService, LLMServiceError


class OpenAIChatService(LLMService):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.chat_model

    def generate_answer(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise LLMServiceError("OPENAI_API_KEY is not configured.")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMServiceError("Answer generation requires the 'openai' package.") from exc

        try:
            client = OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0,
            )
        except Exception as exc:
            raise LLMServiceError(f"Failed to generate answer: {exc}") from exc

        message = response.choices[0].message.content if response.choices else None
        content = (message or "").strip()
        if not content:
            raise LLMServiceError("LLM returned an empty answer.")
        return content
