"""Sends prompts through promptfoo. The results can be opened with `npx promptfoo view`."""

import json
import os
import re
import shutil
import subprocess

import yaml

from prompt_eval.models.base import Engine, Reply, Request, engines

VERSION = "0.126.0"


@engines.register("promptfoo")
class PromptfooEngine(Engine):
    """Lets promptfoo call the model. Needs Node.js."""

    def run(self, requests: list[Request]) -> list[Reply]:
        """Start promptfoo once per reply format, because it only accepts one format per model.

        Args:
            requests: The prompts to send.

        Returns:
            One reply per request, in the same order.

        Raises:
            RuntimeError: If Node.js is missing or promptfoo wrote no result.
        """
        groups: dict[str, list[int]] = {}
        for index, request in enumerate(requests):
            groups.setdefault(json.dumps(request.schema), []).append(index)
        replies: dict[int, Reply] = {}
        for number, (schema, indexes) in enumerate(groups.items(), start=1):
            print(f"promptfoo run {number}/{len(groups)}: {len(indexes)} prompts")
            replies.update(zip(indexes, self._evaluate([requests[i] for i in indexes], json.loads(schema))))
        return [replies[index] for index in range(len(requests))]

    def _evaluate(self, requests: list[Request], schema: dict | None) -> list[Reply]:
        """Write the config, start promptfoo and read its result."""
        self.folder.mkdir(parents=True, exist_ok=True)
        config_file, result_file = self.folder / "config.yaml", self.folder / "result.json"
        config = yaml.safe_dump(self._config(requests, schema), allow_unicode=True, sort_keys=False)
        config_file.write_text(config, encoding="utf-8")
        result_file.unlink(missing_ok=True)  # never read an old result by mistake
        output = self._start(config_file.name, result_file.name)
        if not result_file.exists():
            raise RuntimeError(f"promptfoo failed:\n{output}")
        rows = json.loads(result_file.read_text(encoding="utf-8"))["results"]["results"]
        by_index = {row["testIdx"]: row for row in rows}
        return [self._to_reply(by_index.get(index)) for index in range(len(requests))]

    def _config(self, requests: list[Request], schema: dict | None) -> dict:
        """Translate the requests into a promptfoo config."""
        tests = [{"description": r.label, "vars": {"prompt": self._escape(self._prompt(r))}} for r in requests]
        if schema and "passed" in schema["properties"]:  # so that the promptfoo view shows pass and fail
            for test in tests:
                test["assert"] = [{"type": "javascript", "value": "JSON.parse(output).passed === true"}]
        return {
            "description": f"prompt_eval: {self.platform.settings.name}",
            "prompts": ["{{ prompt }}"],
            "providers": [self.platform.promptfoo_provider(schema)],
            "tests": tests,
        }

    @staticmethod
    def _prompt(request: Request) -> str:
        """Write system and user message as JSON, which promptfoo splits again. Without a system part, keep the text."""
        return json.dumps(request.messages, ensure_ascii=False) if request.system else request.prompt

    @staticmethod
    def _escape(text: str) -> str:
        """Protect all braces. Otherwise promptfoo would run `{{ ... }}` from a question, even `{{ env.SECRET }}`."""
        return re.sub(r"[{}]", lambda brace: f"{{{{ '{brace[0]}' }}}}", text)

    def _start(self, config_name: str, result_name: str) -> str:
        """Run promptfoo and return what it printed."""
        npx = shutil.which("npx")
        if npx is None:
            raise RuntimeError("the engine 'promptfoo' needs Node.js, npx was not found")
        command = [npx, "-y", f"promptfoo@{VERSION}", "eval", "-c", config_name, "-o", result_name]
        command += ["-j", "1", "--no-cache", "--no-table"]
        env = {**os.environ, "PROMPTFOO_DISABLE_TELEMETRY": "1", "PROMPTFOO_DISABLE_UPDATE": "1"}
        process = subprocess.run(  # noqa: S603 - fixed command, prompts are only passed in a file
            command,
            cwd=self.folder,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,  # a failed assertion also gives an error code, so only the result file counts
        )
        return process.stdout + process.stderr

    @staticmethod
    def _to_reply(row: dict | None) -> Reply:
        """Read one result. A failed assertion is not an error, only a missing answer is."""
        response = (row or {}).get("response") or {}
        output = response.get("output")
        if output is None:
            return Reply("", 0, (row or {}).get("error") or "promptfoo returned no answer")
        text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        tokens = response.get("tokenUsage") or {}
        return Reply(
            text,
            round(row["latencyMs"] / 1000, 2),
            input_tokens=tokens.get("prompt"),
            output_tokens=tokens.get("completion"),
        )
