# Notes for contributors and agents

- This code opens real doors. Never send `setRemoteAccess.cgi` or `setPanel.cgi` to a
  real device without the consent of its owner for exactly that action.
- `api/` must not import Home Assistant. Entities must not know endpoints.
- Never repeat a command unless the device answered with 401.
- Never log URLs or raw answers: the login URL contains the password.
- No real names, hardware IDs, addresses or cookies in code, tests, docs or commits.
- Write down new findings about the device in `docs/protocol.md`.
- Use current Home Assistant patterns, without support for versions older than the one
  in `hacs.json`.

New entity: extend `Status` in `api/models.py` and `api/parser.py`, add the platform to
`PLATFORMS`, and add names to both files in `translations/`.

Before every commit: `uv run ruff check . && uv run ruff format --check . && uv run mypy
&& uv run pytest`
