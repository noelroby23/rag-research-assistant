from app.core.config import settings
from app.llm.base import LLMService, LLMServiceError


class GeminiLLMService(LLMService):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.gemini_api_key
        self.model = model or settings.gemini_model

    def generate_answer(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise LLMServiceError("GEMINI_API_KEY is not configured.")

        try:
            import google.generativeai as genai
        except ImportError as exc:
            raise LLMServiceError("Gemini generation requires the 'google-generativeai' package.") from exc

        try:
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(
                model_name=self.model,
                system_instruction=system_prompt,
            )
            response = model.generate_content(
                user_prompt,
                generation_config={"temperature": 0},
            )
        except Exception as exc:
            raise LLMServiceError(f"Failed to generate answer with Gemini: {exc}") from exc

        content = (getattr(response, "text", None) or "").strip()
        if not content:
            raise LLMServiceError("Gemini returned an empty answer.")
        return content
