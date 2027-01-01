# 0002: Local models with Ollama

Status: accepted, since [0008](0008-separate-platform-and-engine.md) other platforms can be chosen. Ollama stays the default
Date: 2026-12-29

## Context
Every run needs many model calls: 120 answers and about 1,000 judge questions. The laptop has a graphics card with 8 GB of memory.

## Decision
All models run locally with Ollama. `gemma4:e4b` writes the answers, `qwen3.5:latest` is the judge.

The judge is a different model, so that no model grades its own answers.

## Alternatives
- Cloud API: stronger models, but costs money per call and sends the data to a provider.
- LM Studio: also local. We chose Ollama because it was already running with suitable models.
- `qwen3.8:27b` as the judge: probably more reliable, but too large for the graphics card and therefore slow.

## Consequences
- \+ No cost per call, and no data leaves the computer.
- \- Small models make more mistakes, also as a judge. Its verdicts have to be checked against our own.
- \- Grading all 120 answers with the judge takes much longer than creating them.
