# Contributing

Thanks for helping improve the ESP32 Network Monitor.

## Ground rules

This project is about **honest measurement**. Contributions must not:

- invent, estimate or hardcode traffic statistics;
- present Wi-Fi frame counts or promiscuous-mode captures as internet usage;
- claim network-wide accounting without a router-side counter source;
- leave placeholder functions or commented-out "TODO" logic in shipped paths.

If something cannot be measured with the available hardware, it must be shown
as `Unavailable` with an explanation – see
[docs/architecture.md](docs/architecture.md).

## Development setup

```bash
cp .env.example .env && chmod 600 .env   # fill in what you need
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt

# backend + dashboard
cd backend && ../.venv/bin/python -m uvicorn app.main:app --port 8099

cd dashboard && npm install && npm run dev

# firmware (no hardware needed to compile)
bash scripts/gen_secrets.sh   # optional
.venv/bin/pio run -d firmware
```

### Running tests

```bash
cd backend && ../.venv/bin/python -m pytest -q
```

The suite includes an **ESP32 emulator** (`backend/tests/esp32_sim.py`): it
speaks the same HTTP/JSON contract as the firmware, so the whole ingest →
accounting → analytics path can be tested in CI without a physical board.
A hardware-in-the-loop test is still the gold standard for firmware changes,
but it is not required for every PR.

The emulator is protocol-level: an ESP32 emulator cannot reproduce the Wi-Fi
PHY or RF behaviour. Do not claim hardware-level verification from it.

## Pull requests

1. Fork the repository and create a topic branch from `main`.
2. Keep the change focused; include tests for behaviour changes.
3. Make sure `pytest`, the firmware build and the dashboard build pass
   (the CI pipeline runs all three).
4. Open a PR using the template and fill in **every** section.

### AI assistance disclosure (required)

Using AI coding agents is allowed – hiding it is not. If an AI agent was used
to produce or review any part of the change, the PR description **must** state:

- the **agent/product** used (e.g. OpenCode, Claude Code, GitHub Copilot,
  Cursor, Codex), and
- the **LLM/model** behind it (e.g. `Claude Sonnet 4.5`, `GPT-5`,
  `SubQ Savant 1.4`).

Example:

> AI assistance: OpenCode with SubQ Savant 1.4 (implementation), GitHub
> Copilot (review)

PRs without the required disclosure may be closed without review. You remain
responsible for the correctness of everything you submit, regardless of which
tool produced it.

### Review

Maintainers review every PR. When GitHub Copilot code review is enabled for the
repository it runs in addition to (never instead of) a human review. Its
comments are suggestions – resolve or explain each one.

## Code style

- **Python**: standard library typing, 100-column lines, no dead code.
- **C++ (firmware)**: 2-space indent, Arduino/ESP-IDF idioms, no blocking work
  in the main loop, no secrets in source.
- **JavaScript/React**: 2-space indent, function components, no external state
  library unless justified.

## Commit messages

Imperative, concise, scoped when useful:

```
backend: handle counter reset when uptime decreases
firmware: register X-Auth-Token header for WebServer
```

## Reporting bugs and security issues

- Functional bugs: use the issue template.
- **Security issues: do not open a public issue** – see [SECURITY.md](SECURITY.md).

## Code of conduct

Participation is covered by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

By contributing you agree that your contribution is licensed under the
[MIT License](LICENSE).
