"""Cliene (renamed from ChromaSwarm on 2026-12-15).

Saved sessions (LangGraph checkpoints in SQLite and Supabase) name their classes by the old module path,
e.g. `chromaswarm.state_machine.pipeline_state.PipelineState`. The old name is therefore kept as an alias:
`import chromaswarm.x` returns the very module `Cliene.x`, so old checkpoints load and nothing is imported twice.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys

OLD = "chromaswarm"


class _OldName(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == OLD or fullname.startswith(OLD + "."):
            return importlib.util.spec_from_loader(fullname, self)
        return None

    def create_module(self, spec):
        module = importlib.import_module(__name__ + spec.name[len(OLD):])
        sys.modules[spec.name] = module
        return module

    def exec_module(self, module):  # already executed under its new name
        pass


if not any(isinstance(f, _OldName) for f in sys.meta_path):
    sys.meta_path.insert(0, _OldName())  # first: the path finder would load a second copy from Cliene/__path__
