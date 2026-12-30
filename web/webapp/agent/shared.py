"""The engine's own planning and hosting code (tools/planning.py, tools/hosting.py, tools/mend.py, tools/pagetext.py), which a computer's
workouts run through `./harmonicfitness plan` and `host`: the site calls the same functions, so the two can't drift apart."""
import os

from .. import enginelib

ROOT = os.environ.get("HARMONICFITNESS_ENGINE_ROOT", "").strip() or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
pagetext, planning, hosting, mend = enginelib.modules(ROOT, "pagetext", "planning", "hosting", "mend")
