# Agent Guidelines — agent-eval-bench

- **Repository status**: `agent-eval-bench` is an incubating scored-evaluation harness for agent teams (`hairglasses-oss/agent-eval-bench`, MIT licensed).
- **Publication hygiene**: Never commit internal hostnames, RFC1918/CGNAT IP addresses, local workstation home paths, credentials, or proprietary artifacts.
- **Safety & verification**: Default all mutating commands to dry-run (`--apply` required), refuse symlinks on target paths, keep MCP tool surfaces `<= 8` with OS FD-1 stdio isolation, and run `./bin/gate --json` before committing.
- **Mirrors**: `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` MUST remain byte-identical.
- **Authorship**: Commit strictly as `Mitch <mitch@hairglasses.studio>` with zero AI or co-author attribution trailers.
