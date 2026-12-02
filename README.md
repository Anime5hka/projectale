# Projectale

An AI coach for people who write code with AI.

Projectale analyzes your vibe-coding sessions, shows where you could have worked better, and reinforces useful techniques with short exercises based on your own projects. Along the way it trains project thinking: setting tasks, breaking them into steps, checking results, and understanding a project's logic and architecture.

## How it works

- **Session analysis.** Runs locally and connects to AI coding tools (Claude Code, Antigravity) through adapters.
- **Reports with techniques.** AI reviews how you set tasks, split the work into steps and verified the result, finds a specific moment that could have gone better, and suggests a technique from a base of best practices (Anthropic, OpenAI and Google courses).
- **Micro-exercises during generation.** While the AI writes code, you answer short questions about your project: "What does this function do?", "How are these modules connected?"
- **Progress dashboard.** All reports are collected on a local website, with charts of the techniques you have mastered.

## Status

Early development. Done so far: data model, local SQLite storage, the Claude Code adapter and a first technique base (from Anthropic's documentation).

## Requirements

- Python 3.10+
- No third-party dependencies yet

## Usage

Import your Claude Code sessions into the local database (`~/.projectale/`):

```
python -m projectale import
```

## Running tests

```
python -m unittest discover -s tests -v
```

## Project structure

```
projectale/
  models.py   — data model: Session, Message, Report, Finding
  config.py   — paths to logs and local data
  storage.py  — local SQLite storage
  techniques.json — best practices with sources (loaded by techniques.py)
  adapters/   — turn tool logs into sessions (Claude Code)
  __main__.py — command line entry point
tests/        — unit tests
```
