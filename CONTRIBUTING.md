# Contributing to MIRA

1. Read `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, and `docs/OPEN_SOURCE.md`.
2. Respect frozen contracts in `mira/contracts.py`. Contract changes require explicit tests in `tests/test_contracts.py`.
3. Never commit real credentials, private URLs, cookies, or raw traffic dumps.
4. Run the full test suite before opening a PR:
   ```bash
   python3 -m pytest tests/ -v
   ```
5. Clearly distinguish implemented/tested behavior from proposed or unverified behavior.
