# Cliene

Cliene helps users build frontend interfaces through a 12-step workflow.

- **Creative:** develop a page from a brief, design knowledge and user assets.
- **Clone:** read a public URL, preserve its frontend resources, measure components and compare the rebuilt page with the reference.

Repository: [Chuki1234/Cliene](https://github.com/Chuki1234/Cliene).

## Run locally

From the project root:

```sh
cd backend
uv sync --frozen
uv run uvicorn Cliene.main:app --port 8100 --reload
```

In another terminal:

```sh
cd studio
npm ci
npm run dev
```

Studio runs at http://localhost:3000; backend at http://localhost:8100.
Configure provider credentials in `backend/.env` using `backend/.env.example`.

## Project name

The project and GitHub repository were renamed from ChromaSwarm to **Cliene** on 2026-12-15.
The Python package is now `Cliene` (`backend/Cliene`); the old name `chromaswarm` stays importable as an alias so saved sessions still load. `CHROMASWARM_*` environment variables and existing browser storage keys are unchanged.

See [architecture and handoff](docs/00_HANDOFF_CLAUDE.md), [frontend standards](docs/03_FRONTEND_STANDARDS.md), and [Clone validation status](docs/21_CLONE_NATIVE_EXPERIENCE_WORKFLOW.md).
