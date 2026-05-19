from llm.base_llm_client import BaseLLMClient

class Summarizer:
    def __init__(self, llm_client: BaseLLMClient):
        self.llm = llm_client
    
    async def summarize_text(self, text: str, max_words: int = 100) -> str:
        prompt = f"Summarize the following text in under {max_words} words:\n\n{text}"
        return await self.llm.generate(prompt)
