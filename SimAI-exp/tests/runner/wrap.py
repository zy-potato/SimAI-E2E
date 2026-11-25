#!/usr/bin/env python3
"""Run run_experiment.py with a controllable clock. FAKE_NOW=ISO, FAKE_TICK=seconds per read."""
import datetime as real, importlib.util, os, sys, types
spec = importlib.util.spec_from_file_location("run_experiment", str(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools/run_experiment.py")))
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
state = {"t": real.datetime.fromisoformat(os.environ.get("FAKE_NOW", "2026-11-02T10:00:00")), "reads": 0}
class Fake(real.datetime):
    @classmethod
    def now(cls, tz=None):
        t = state["t"]; state["t"] += real.timedelta(seconds=float(os.environ.get("FAKE_TICK", 0)))
        return cls(t.year, t.month, t.day, t.hour, t.minute, t.second)
mod.datetime = types.SimpleNamespace(datetime=Fake, date=real.date)
mod.main()
