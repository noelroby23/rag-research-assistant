from app.llm.base import LLMService
from app.models.chat import ChatMessage
from app.services.prompt_builder import PromptBuilder
from app.services.retrieval_service import RetrievedChunk


class AnswerService:
    def __init__(self, llm_service: LLMService, prompt_builder: PromptBuilder | None = None) -> None:
        self.llm_service = llm_service
        self.prompt_builder = prompt_builder or PromptBuilder()

    def generate_answer(
        self,
        question: str,
        retrieved_chunks: list[RetrievedChunk],
        chat_history: list[ChatMessage] | None = None,
    ) -> str:
        prompt = self.prompt_builder.build(
            question=question,
            retrieved_chunks=retrieved_chunks,
            chat_history=chat_history,
        )
        return self.llm_service.generate_answer(
            system_prompt=prompt.system_prompt,
            user_prompt=prompt.user_prompt,
        )
