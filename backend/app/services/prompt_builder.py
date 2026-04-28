from dataclasses import dataclass

from app.models.chat import ChatMessage
from app.services.retrieval_service import RetrievedChunk


@dataclass(frozen=True)
class PromptBundle:
    system_prompt: str
    user_prompt: str


class PromptBuilder:
    def build(
        self,
        question: str,
        retrieved_chunks: list[RetrievedChunk],
        chat_history: list[ChatMessage] | None = None,
    ) -> PromptBundle:
        history_block = self._format_history(chat_history or [])
        sources_block = self._format_sources(retrieved_chunks)

        system_prompt = (
            "You are a grounded research assistant. Answer only from the provided source excerpts. "
            "Do not use outside knowledge. If the sources do not contain enough information, say: "
            "'The uploaded documents do not provide enough information to answer that question.' "
            "When you answer from the sources, cite source labels inline such as [S1] or [S2]."
        )
        user_prompt = (
            f"Question:\n{question}\n\n"
            f"Conversation History:\n{history_block}\n\n"
            f"Sources:\n{sources_block}\n\n"
            "Write a concise answer grounded in the sources above."
        )
        return PromptBundle(system_prompt=system_prompt, user_prompt=user_prompt)

    def _format_history(self, chat_history: list[ChatMessage]) -> str:
        if not chat_history:
            return "No prior chat history."

        lines = [f"- {message.role.value}: {message.content}" for message in chat_history]
        return "\n".join(lines)

    def _format_sources(self, retrieved_chunks: list[RetrievedChunk]) -> str:
        lines: list[str] = []
        for chunk in retrieved_chunks:
            page_part = f"page {chunk.page_number}" if chunk.page_number is not None else "page unknown"
            lines.append(
                f"[{chunk.source_label}] {chunk.filename} | {page_part} | chunk {chunk.chunk_index}\n{chunk.text}"
            )
        return "\n\n".join(lines)
