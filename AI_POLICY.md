# AI Usage Policy

1. Maintainers may use coding assistants during research, scaffolding, verification, and documentation passes.
2. Any AI-assisted workflow must be disclosed in Pull Request summaries only; Git commits and release artifacts stay attributed strictly to `Mitch <mitch@hairglasses.studio>` with zero AI or co-author commit trailers.
3. Unattended automated bots must never approve PRs, bypass failing gates, or interact with public issues without human review.
4. Every AI-generated module requires deterministic local unit tests plus negative red-control fixtures that prove failure modes fail closed.
