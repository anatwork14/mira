# Contributing to MIRA

Thank you for your interest in contributing to MIRA.

## Development Principles
1. **Fail-Closed Security:** LLM outputs (`SecurityAssessment`, `IntentAssessment`) are strictly advisory and must never grant permissions or weaken `DENY`/`WARN`.
2. **Privacy First:** Never log or persist raw credentials, authorization headers, cookies, or full traffic payloads.
3. **No Silent Mock Substitutions:** Unit tests may use isolated temp DBs or offline fallbacks, but release qualification must verify actual runtime components.

## Running Checks Before a Pull Request
```bash
bash scripts/ci_check.sh
```
