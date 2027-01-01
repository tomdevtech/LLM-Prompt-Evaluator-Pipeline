"""Every service with the chat API of OpenAI, e.g. LM Studio, vLLM or OpenAI itself."""

import os

import httpx

from prompt_eval.models.base import ModelSettings, Platform, Reply, Request, platforms


@platforms.register("openai_compatible")
class OpenAICompatiblePlatform(Platform):
    """Talks to `<url>/chat/completions`. `options` takes all other fields of this API."""

    TIMEOUT = 600  # seconds, local models can be slow

    def __init__(self, settings: ModelSettings):
        """Read the key and check the settings.

        Args:
            settings: The model and its settings.

        Raises:
            ValueError: If the address or the environment variable with the key is missing.
        """
        super().__init__(settings)
        if not settings.url:
            raise ValueError("the platform 'openai_compatible' needs 'url', e.g. http://localhost:1234/v1")
        self.url = settings.url.rstrip("/")
        self.headers = {}
        if settings.api_key_env:
            if not (key := os.environ.get(settings.api_key_env)):
                raise ValueError(f"the environment variable '{settings.api_key_env}' with the API key is not set")
            self.headers["Authorization"] = f"Bearer {key}"

    def ask(self, request: Request) -> Reply:
        """Send one prompt.

        Args:
            request: The prompt to send.

        Returns:
            The reply with its tokens.

        Raises:
            RuntimeError: If the service refuses the request or sends no text.
        """
        body = {
            "model": self.settings.name,
            "messages": [{"role": "user", "content": request.prompt}],
            **self.settings.given(temperature="temperature", seed="seed", max_tokens="max_tokens"),
        }
        if request.schema:
            body["response_format"] = self._format(request.schema)
        response = httpx.post(f"{self.url}/chat/completions", json=body, headers=self.headers, timeout=self.TIMEOUT)
        if response.is_error:
            raise RuntimeError(f"status {response.status_code}: {response.text[:300]}")
        data = response.json()
        text = data["choices"][0]["message"].get("content")
        if text is None:
            raise RuntimeError("the service sent no text")
        usage = data.get("usage") or {}
        return Reply(text, input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"))

    def promptfoo_provider(self, schema: dict | None) -> dict:
        """Describe the model for promptfoo.

        Args:
            schema: JSON schema that the replies have to follow, None for free text.

        Returns:
            One entry for `providers`. It names the variable with the key, but never contains the key.
        """
        settings = self.settings
        config = {name: getattr(settings, name) for name in ("temperature", "seed", "max_tokens")}
        config = {name: value for name, value in config.items() if value is not None}
        config |= {"apiBaseUrl": self.url, "passthrough": settings.options}
        # without a key, promptfoo would send OPENAI_API_KEY to this address
        config |= {"apiKeyEnvar": settings.api_key_env} if settings.api_key_env else {"apiKey": "not-needed"}
        if schema:
            config["response_format"] = self._format(schema)
        return {"id": f"openai:chat:{settings.name}", "config": config}

    @staticmethod
    def _format(schema: dict) -> dict:
        """Ask for JSON in exactly this shape."""
        strict = {**schema, "additionalProperties": False}
        return {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": strict}}
