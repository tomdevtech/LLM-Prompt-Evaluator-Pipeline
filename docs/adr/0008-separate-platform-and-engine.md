# 0008: Separate platform and engine, and find implementations by name

Status: accepted
Date: 2027-01-01

## Context
The interface `Model` mixed two questions: where a model runs and who sends the prompts. Both implementations could only use Ollama. A new one had to be added in three places. Judge graders were created by fixed code and could not be extended.

## Decision
- `Platform` knows the API of a service, `Engine` works through the prompts of a run. Every engine works with both platforms.
- `openai_compatible` covers all services with the chat API of OpenAI, e.g. LM Studio and vLLM. Ollama keeps its own class, because `num_ctx` cannot be set through that API, and our prompts contain long shop rules.
- Platforms, engines, graders and metrics register themselves by name. The program loads all files of their folder.
- Model settings have the same names on every platform. Special ones go into `options`.
- Comparison and gate stay fixed.

## Alternatives
- One class per combination of platform and engine: the same code several times.
- One class per service, e.g. LM Studio and vLLM: the same code again, because their API is the same.
- Installable plugins: more than we need now.

## Consequences
- \+ A new part is one file with one class.
- \+ Answers and judge can run on different platforms.
- \- Old configs have to be changed: `num_predict` is now `max_tokens`, `num_ctx` and `think` are in `options`. Runs made before cannot be compared with new ones.
- \- Services differ in details, e.g. some ignore `seed`. So far we have only tested Ollama with both APIs.
