# Release checklist and compatibility

Moved out of the README so that its first screen is about what the tool does. The checklist and the table are unchanged.

## Release checklist

1. Zero internal hostnames, workstation home paths, RFC1918/CGNAT literals, secrets, or proprietary assets in tracked git history.
2. Commits carry the real human author and no AI or co-author attribution trailers.
3. The local gate (`./bin/gate --json`) returns `exitCode == 0` with `0` findings.
4. Byte-identical `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` instruction mirrors plus `< 6 KB` `llms.txt`.

## Compatibility

The "Target" label means the repository is written so that this harness can work on it; it is not a statement that the harness was run against this repository. The only thing the code runs is the `command` adapter, which pipes text to any command, so any of these CLIs can be wrapped in a script.

| Agent Harness | Intended Support | Notes |
| :--- | :--- | :--- |
| Claude Code | Target | Uses shared `AGENTS.md`; `--model command --cmd "claude -p"` for real-model runs |
| Codex CLI | Target | Uses `AGENTS.md` and non-interactive CLI flags |
| Gemini CLI | Target | Uses `GEMINI.md` mirror and bounded outputs |
| Antigravity | Target | Uses the `AGENTS.md` mirror and local gate verification |

## Not covered

- No run of the bench against a real agent is recorded in this repository.
- The table says nothing about which versions of these CLIs work.
