# Copilot review instructions

You are reviewing a PR in the **ESP32 Network Monitor** project (ESP32 firmware in
C++/Arduino, FastAPI + SQLite backend, React dashboard, Telegram bot).

Focus your review on these project-specific risks:

1. **Honesty of measurements** – flag any code that estimates, fabricates or
   hardcodes traffic statistics, or that presents Wi-Fi frame counts /
   promiscuous captures as internet data usage. Values that cannot be measured
   must be `Unavailable`, never zero or a guess.
2. **Counter accounting** – cumulative byte counters may reset on reboot.
   Deltas must handle `current < previous`, and first samples are baselines.
   History must never go backwards, and values from different sources must
   never be summed (double counting).
3. **Scope labelling** – router = network-wide, ESP32 = only the monitor node,
   host = only that computer. Any UI/Telegram text that claims a wider scope
   than the source provides is a bug.
4. **Secrets** – no tokens, Wi-Fi passwords or keys in source, tests, docs,
   logs, or the dashboard bundle. They belong in `.env` / NVS only.
5. **Firmware robustness** – no blocking work in the Arduino loop, no data
   races on shared state, bounded buffers (no `strcpy`), watchdog-safe paths.
6. **Tests** – behaviour changes should come with tests; the ESP32 emulator
   (`backend/tests/esp32_sim.py`) covers the protocol contract without hardware.
7. **AI disclosure** – the PR template must name any AI agent and LLM used.

Style: keep comments factual, prefer small functions, and do not leave
placeholder/TODO logic in shipped paths.
