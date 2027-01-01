"""Local models with Ollama."""

import ollama

from prompt_eval.models.base import ModelSettings, Platform, Reply, Request, platforms


@platforms.register("ollama")
class OllamaPlatform(Platform):
    """Talks to Ollama. `options` takes `think` and all options of Ollama, e.g. `num_ctx`."""

    def __init__(self, settings: ModelSettings):
        """Prepare the connection.

        Args:
            settings: The model and its settings.
        """
        super().__init__(settings)
        self.options = settings.given(temperature="temperature", seed="seed", max_tokens="num_predict")
        self.think = self.options.pop("think", False)
        self.client = ollama.Client(host=settings.url)

    def ask(self, request: Request) -> Reply:
        """Send one prompt.

        Args:
            request: The prompt to send.

        Returns:
            The reply with its tokens.
        """
        response = self.client.chat(
            model=self.settings.name,
            messages=[{"role": "user", "content": request.prompt}],
            options=self.options,
            format=request.schema,
            think=self.think,
        )
        return Reply(
            response.message.content, input_tokens=response.prompt_eval_count, output_tokens=response.eval_count
        )

    def promptfoo_provider(self, schema: dict | None) -> dict:
        """Describe the model for promptfoo.

        Args:
            schema: JSON schema that the replies have to follow, None for free text.

        Returns:
            One entry for `providers`.
        """
        config = {**self.options, "think": self.think}
        if schema:
            config["passthrough"] = {"format": schema}
        provider = {"id": f"ollama:chat:{self.settings.name}", "config": config}
        return {**provider, "env": {"OLLAMA_BASE_URL": self.settings.url}} if self.settings.url else provider
