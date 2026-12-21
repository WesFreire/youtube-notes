from dataclasses import dataclass
from typing import Protocol

from youtube_notes.notes.settings import LlmSettings

REQUEST_TIMEOUT = 300


@dataclass
class LlmReply:
    content: str
    finish_reason: str


class LlmClient(Protocol):
    def complete(self, messages: list[dict[str, str]]) -> LlmReply: ...


class LlmError(Exception):
    message = ""


class LlmAuthRejected(LlmError):
    message = "The model provider rejected the API key"


class LlmUnreachable(LlmError):
    message = "Could not reach the model provider"


class LlmTimeout(LlmError):
    message = "The model provider timed out"


class LlmRateLimited(LlmError):
    message = "The model provider rate-limited the request"


class LlmFailed(LlmError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.message = f"The model provider returned an error: {detail}"


class OpenAICompatibleClient:
    def __init__(self, settings: LlmSettings, client=None) -> None:
        import openai

        self.settings = settings
        if client is None:
            options = {"base_url": settings.base_url} if settings.base_url else {}
            client = openai.OpenAI(api_key=settings.api_key, **options)
        self.client = client

    def complete(self, messages: list[dict[str, str]]) -> LlmReply:
        import openai

        try:
            response = self.client.chat.completions.create(
                model=self.settings.model, messages=messages, timeout=REQUEST_TIMEOUT
            )
        except openai.APITimeoutError as e:
            raise LlmTimeout() from e
        except openai.APIConnectionError as e:
            raise LlmUnreachable() from e
        except openai.AuthenticationError as e:
            raise LlmAuthRejected() from e
        except openai.RateLimitError as e:
            raise LlmRateLimited() from e
        except openai.APIError as e:
            raise LlmFailed(e.message) from e
        choice = response.choices[0]
        return LlmReply(
            content=choice.message.content or "", finish_reason=choice.finish_reason
        )
