# Truncate vs compact with a real model: results

Question: does the truncate vs compact result from the deterministic `lookup` reader hold when a real model answers?

Short answer: yes, exactly. On this task set a real model scored the same on every task as the `lookup` reader, under both policies. The outcome was decided by what the context policy kept, not by the model.

## Command and run

```console
$ ./bin/eval-bench ab --tasks fixtures/tasks/context-v1.jsonl --a truncate --b compact \
    --model command \
    --cmd "claude -p --model claude-sonnet-5-6 --tools '' --setting-sources '' --strict-mcp-config --disable-slash-commands --no-session-persistence" \
    --keep-home --timeout 120 --out runs/real-ab.json --apply
```

- Date: 2026-12-26 (US Pacific; the runs finished after 06:00 UTC on 2026-12-27).
- Code: tag `v0.1.0` (commit `eecd49d`). Model: `claude-sonnet-5-6` through Claude Code 2.1.358 in print mode, on a subscription sign-in. No API key.
- 30 tasks x 2 policies = 60 model calls per run, budget 400 words. Run twice, back to back: 162 and 160 seconds wall clock, 0 errors, and the two score tables are identical line for line.
- Machine-readable result of the second run: `docs/real-model-ab-results.json` (schema `agent-eval-bench/compare@1`). The first run printed its table but wrote no file, because `--apply` was missing.

Why the command differs from the README example (`--cmd "claude -p"`):

- `--tools ''` gives the model no tools, so it can only answer from the prompt. Nothing the model writes is executed, and answers are graded by string match.
- `--setting-sources ''`, `--strict-mcp-config` and `--disable-slash-commands` keep the user's own settings, instruction files, MCP servers and skills out of the call. A one-line test prompt with these flags used about 3,650 input tokens in total, so each call is the task prompt plus the stock system prompt and nothing else.
- `--keep-home` is needed because this CLI reads its sign-in from the real home directory. The flags above are what keeps the run clean instead.
- `--no-session-persistence` leaves no session files behind.

## Result

| Policy | Pass | Wrong | Missing | Error | Pass rate (95% interval) |
| :--- | ---: | ---: | ---: | ---: | :--- |
| truncate | 10 | 0 | 20 | 0 | 33.3% (19.2% - 51.2%) |
| compact | 20 | 5 | 5 | 0 | 66.7% (48.8% - 80.8%) |

Paired by task: compact wins 10, loses 0, ties 20. Exact two-sided sign test p = 0.001953.

| Kind | truncate | compact |
| :--- | ---: | ---: |
| `marked_early` | 0/5 | 5/5 |
| `prose_early` | 0/5 | 0/5 |
| `recent` | 5/5 | 5/5 |
| `revised_marked` | 0/5 | 5/5 |
| `revised_prose` | 0/5 | 0/5 |
| `revised_recent` | 5/5 | 5/5 |

## Compared with the `lookup` reader

The same command with `--model lookup` (no model call) gives the same counts in every cell: pass, wrong, missing and error for both policies, the per-kind passes, and the same ten winning task ids. The real model answered correctly every time the fact survived in its context, and never recovered a fact the policy had dropped.

What that means for this suite:

- The ten wins for compact are the ten tasks whose early fact carries an explicit marker, which compaction keeps and truncation drops.
- Both policies fail all ten tasks where the early fact is stated only in prose. Under compact, five of those are `wrong` (the answer contained a forbidden value, which in this suite is the stale one) and five are `missing`; the result file counts them per policy, not per kind. A stale value that reaches the model is worse than no value: the model states it as the answer.
- Both policies pass the ten tasks where the fact is recent.

## What this does not show

- One model, one budget (400 words), 30 tasks, five per kind. A 5/5 or 0/5 cell says the effect is large on these tasks, not how large it is in general.
- The task set is synthetic and was written so that each kind isolates one trade-off. Real conversations mix them.
- The model had no tools and no way to look anything up. A model with retrieval or a file to re-read could recover a dropped fact; this run does not measure that.
- Agreement with `lookup` is a property of these tasks: each has one fact and one question. It is not evidence that a real model reads like a string matcher on harder material.
- No cost or latency comparison between policies was made beyond the wall-clock times above.
