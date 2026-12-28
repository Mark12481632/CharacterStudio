# Development workflow

Read docs/design.md and docs/handover.md before editing. Keep provider logic independent of Flask. Preserve loopback binding and server-side secrets. Never commit credentials, local data, user images, prompts, caches or build outputs. Use synthetic fixtures and mock paid calls. Update tests and documentation with behaviour changes. Run every CI check locally. Review git diff --cached and git status before committing. Keep these instructions usable across development agents.
