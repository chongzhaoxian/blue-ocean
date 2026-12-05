# Blue Ocean

Blue Ocean is a hackathon prototype for regional retail managers. It compares
weekly store performance, investigates sales gaps, and shows the evidence behind
each reviewed finding. Store and sales data are synthetic.

## Run locally

```sh
uv sync --python 3.11
uv run streamlit run app/main.py
```

The dashboard opens with a bundled synthetic preview when a local world is
unavailable. Read the [dashboard guide](app/README.md) for dataset setup and the
[agent guide](agent_team/README.md) for live investigations. Live AI features
use GPT-6.2 Sol with Fast processing requested.

Keep local data, run logs and the OpenAI API key in `~/blue-ocean-data/`.
The API key belongs in that directory’s `.env` file.

## Develop

Run `uv run python -m pytest --import-mode=importlib` before submitting changes.
See [AGENTS.md](AGENTS.md) for the team workflow and repository conventions.
