#!/usr/bin/env python3
"""Regression tests for SimAI-exp/tools/run_experiment.py (144 checks, about 3 minutes).

    python3 SimAI-exp/tests/runner/test_runner.py

Runs the real runner against a fake simulator (fake_sim.sh) and a controllable clock (wrap.py),
in temporary directories that are removed afterwards. The last two checks also read the real
simulator binary to test the fingerprint, so build it first.
"""
import hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
import yaml
SP = Path(__file__).resolve().parent
ROOT = SP.parents[2]
TMP = Path(tempfile.mkdtemp(prefix="runner_test_"))
WRAP, SIM = SP / "wrap.py", SP / "fake_sim.sh"
results = []
def check(name, ok, detail=""):
    results.append(ok); print(("PASS " if ok else "FAIL ") + name + (f"   [{detail}]" if detail and not ok else ""))
def snap(root):
    return {str(p.relative_to(root)): (hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir") for p in sorted(root.rglob("*"))}
class Env:
    def __init__(self, exp="p0-x", **spec):
        self.d = Path(tempfile.mkdtemp(dir=TMP, prefix="t_"))
        self.root = self.d / "runs"; self.root.mkdir()
        (self.d / "topo").write_text("t\n"); (self.d / "wl").write_text("w\n")
        (self.d / "base.conf").write_text("ENABLE_MONITOR 1\nMON_END 100\n")
        self.sim = self.d / "sim"; shutil.copy(SIM, self.sim)
        self.exp = exp
        self.spec = {"id": exp, "topology": str(self.d/"topo"), "workload": str(self.d/"wl"), "conf_template": str(self.d/"base.conf"),
                     "cases": [{"name": "dcqcn", "conf": {"CC_MODE": 1}}, {"name": "hpcc", "conf": {"CC_MODE": 3}}], **spec}
    def write(self): (self.d/"spec.yaml").write_text(yaml.safe_dump(self.spec))
    def cmd(self, *a, exp=None, now="2026-11-02T10:00:00", tick=0, mode="", allow=True):
        self.write()
        c = [sys.executable, str(WRAP), exp or self.exp, "--spec", str(self.d/"spec.yaml"), "--runs-root", str(self.root), "--simulator", str(self.sim)]
        if allow: c.append("--allow-dirty")
        e = {**os.environ, "FAKE_NOW": now, "FAKE_TICK": str(tick), "FAKE_MODE": mode}
        return c + list(a), e
    def run(self, *a, **k):
        c, e = self.cmd(*a, **k); return subprocess.run(c, env=e, capture_output=True, text=True, timeout=120)
    def b(self, rel): return self.root / rel
    def tree(self): return snap(self.root)

# ---- layout
e = Env("p0-x"); r = e.run()
check("first command returns 0", r.returncode == 0, r.stderr)
check("single repeat still has s1", (e.b("202611/1102-p0-x/dcqcn/s1/manifest.json")).is_file())
check("layout has raw/monitor and run.conf", (e.b("202611/1102-p0-x/hpcc/s1/raw/monitor")).is_dir() and (e.b("202611/1102-p0-x/hpcc/s1/run.conf")).is_file())
m = json.loads(e.b("202611/1102-p0-x/dcqcn/s1/manifest.json").read_text())
check("manifest run_id is the relative path", m["run_id"] == "202611/1102-p0-x/dcqcn/s1", m["run_id"])
check("manifest repeat and seed = repeat", m["repeat"] == 1 and m["seed"] == 1 and "seed_effective" not in m)
check("manifest finished", m["status"] == "finished")
conf = e.b("202611/1102-p0-x/dcqcn/s1/run.conf").read_text()
check("conf output paths point inside the run", str(e.b("202611/1102-p0-x/dcqcn/s1/raw/monitor/qlen.csv")) in conf)
check("run.conf has the case setting", "CC_MODE 1" in conf)
check("only the expected top level", sorted(p.name for p in e.root.iterdir()) == ["202611"])

# ---- refuse existing, nothing changes
before = e.tree(); r = e.run()
check("same day repeat refused", r.returncode != 0 and "already exist" in r.stderr, r.stderr)
check("refusal changed nothing", e.tree() == before)
r = e.run("--only", "hpcc")
check("existing --only refused", r.returncode != 0 and e.tree() == before)

# ---- add a new case to the same batch
e.spec["cases"].append({"name": "timely", "conf": {"CC_MODE": 7}})
r = e.run()
check("full spec with one new case refused, hint names it", r.returncode != 0 and "--only timely" in r.stderr and e.tree() == before, r.stderr)
r = e.run("--only", "timely")
check("--only new case added", r.returncode == 0 and e.b("202611/1102-p0-x/timely/s1/manifest.json").is_file(), r.stderr)
check("old cases unchanged after adding", all(e.tree()[k] == v for k, v in before.items()))

# ---- comparability guards
base = e.tree()
e.spec["cases"].append({"name": "dctcp", "conf": {"CC_MODE": 8}})
e.spec["conf"] = {"MON_END": 5}
r = e.run("--only", "dctcp")
check("changed shared conf refused", r.returncode != 0 and "different settings" in r.stderr and e.tree() == base, r.stderr)
del e.spec["conf"]
(e.d/"wl").write_text("other\n"); r = e.run("--only", "dctcp")
check("changed workload file refused", r.returncode != 0 and "workload file" in r.stderr and e.tree() == base, r.stderr)
(e.d/"wl").write_text("w\n")
(e.d/"topo").write_text("other\n"); r = e.run("--only", "dctcp")
check("changed topology file refused", r.returncode != 0 and "topology file" in r.stderr and e.tree() == base, r.stderr)
(e.d/"topo").write_text("t\n")
orig = e.sim.read_bytes(); e.sim.write_bytes(orig + b"\n# rebuilt\n"); r = e.run("--only", "dctcp")
check("different simulator refused", r.returncode != 0 and "different simulator" in r.stderr and e.tree() == base, r.stderr)
e.sim.write_bytes(orig); 
r = e.run("--only", "dctcp", "--tag", "v2")
check("--tag gets around a guard honestly", r.returncode == 0 and e.b("202611/1102-p0-x-v2/dctcp/s1").is_dir(), r.stderr)
e.spec["cases"][0]["conf"]["CC_MODE"] = 9; r = e.run("--only", "dcqcn", "--repeats", "2-2")
check("changed case settings for more repeats refused", r.returncode != 0 and "different settings" in r.stderr, r.stderr)
e.spec["cases"][0]["conf"]["CC_MODE"] = 1
r = e.run("--only", "dcqcn", "--repeats", "2-2")
check("adding s2 to a case with same settings works", r.returncode == 0 and e.b("202611/1102-p0-x/dcqcn/s2").is_dir(), r.stderr)
r = e.run("--only", "dctcp", "--dry-run")
check("dry run of allowed add ok", r.returncode == 0 and "new" in r.stdout, r.stderr)

# ---- conf_files: per-CC parameter files between the template and the spec conf
e = Env("p0-y")
(e.d/"cc.conf").write_text("# shared parameters\nRATE_AI 80Mb/s  # vendor value\nKMIN_MAP 2 1 2 3 4\n\nU_TARGET 0.95\n")
(e.d/"hp.conf").write_text("RATE_AI 200Mb/s\n")
e.spec["conf_files"] = [str(e.d/"cc.conf")]; e.spec["conf"] = {"U_TARGET": 0.9}
e.spec["cases"][1]["conf_files"] = [str(e.d/"hp.conf")]
r = e.run()
c1 = e.b("202611/1102-p0-y/dcqcn/s1/run.conf").read_text(); c3 = e.b("202611/1102-p0-y/hpcc/s1/run.conf").read_text()
check("conf_files values reach run.conf", r.returncode == 0 and "RATE_AI 80Mb/s" in c1 and "KMIN_MAP 2 1 2 3 4" in c1, r.stderr + c1)
check("comments and blank lines of conf_files are dropped", "#" not in c1 and "vendor" not in c1, c1)
check("case conf_files come after the spec's", "RATE_AI 200Mb/s" in c3 and "RATE_AI 80Mb/s" not in c3, c3)
check("spec conf beats conf_files", "U_TARGET 0.9\n" in c1 and "U_TARGET 0.95" not in c1, c1)
m = json.loads(e.b("202611/1102-p0-y/hpcc/s1/manifest.json").read_text())
check("manifest records template and conf_files hashes", len(m["conf_inputs_sha256"]) == 3 and bool(m["conf_template_sha256"]), str(m.get("conf_inputs_sha256")))
before = e.tree()
(e.d/"hp.conf").write_text("RATE_AI 160Mb/s\n"); r = e.run("--only", "hpcc", "--repeats", "2-2")
check("changed conf_files refused", r.returncode != 0 and "conf_files" in r.stderr and e.tree() == before, r.stderr)
(e.d/"hp.conf").write_text("RATE_AI 200Mb/s\n"); r = e.run("--only", "hpcc", "--repeats", "2-2")
check("unchanged conf_files can add repeats", r.returncode == 0 and e.b("202611/1102-p0-y/hpcc/s2").is_dir(), r.stderr)
before = e.tree()
(e.d/"base.conf").write_text("ENABLE_MONITOR 1\nMON_END 200\n"); e.spec["cases"].append({"name": "timely", "conf": {"CC_MODE": 7}})
r = e.run("--only", "timely")
check("changed conf template refused even for a new case", r.returncode != 0 and "conf template" in r.stderr and e.tree() == before, r.stderr)
(e.d/"base.conf").write_text("ENABLE_MONITOR 1\nMON_END 100\n"); e.spec["cases"].pop()
(e.d/"seed.conf").write_text("SEED 3\n"); e.spec["conf_files"] = [str(e.d/"seed.conf")]; r = e.run("--tag", "b")
check("SEED in conf_files refused", r.returncode != 0 and "SEED" in r.stderr and e.tree() == before, r.stderr)
e.spec["conf_files"] = str(e.d/"cc.conf"); r = e.run("--tag", "c")
check("conf_files that is not a list refused", r.returncode != 0 and "list" in r.stderr and e.tree() == before, r.stderr)
e.spec["conf_files"] = [str(e.d/"missing.conf")]; r = e.run("--tag", "d")
check("missing conf file refused", r.returncode != 0 and "not found" in r.stderr and e.tree() == before, r.stderr)

# ---- flow_file: injected flows (FIX-014/020) are linked into raw/ and hashed into the manifest
e = Env("p0-f")
(e.d/"flows.txt").write_text("DAG 1\n0 0 8 3 100 4096 0 0 0\n")
e.spec["flow_file"] = str(e.d/"flows.txt")
e.spec["cases"].append({"name": "own", "conf": {"CC_MODE": 3}, "flow_file": str(e.d/"own.txt")})
(e.d/"own.txt").write_text("1\n0 8 3 100 4096 0\n")
r = e.run()
lnk = e.b("202611/1102-p0-f/dcqcn/s1/raw/flow.txt")
m = json.loads(e.b("202611/1102-p0-f/dcqcn/s1/manifest.json").read_text())
check("flow_file is linked into raw/flow.txt", r.returncode == 0 and lnk.is_symlink() and lnk.resolve() == (e.d/"flows.txt").resolve(), r.stderr)
check("manifest records flow_file and its hash", m.get("flow_file") == str(e.d/"flows.txt") and
      m.get("flow_file_sha256") == hashlib.sha256((e.d/"flows.txt").read_bytes()).hexdigest(), str(m.get("flow_file")))
check("a case's flow_file overrides the spec's", e.b("202611/1102-p0-f/own/s1/raw/flow.txt").resolve() == (e.d/"own.txt").resolve())
(e.d/"flows.txt").write_text("DAG 1\n0 0 9 3 100 4096 0 0 0\n"); r = e.run("--only", "dcqcn", "--repeats", "2-2")
check("changed flow_file refused", r.returncode != 0 and "flow_file file" in r.stderr and not e.b("202611/1102-p0-f/dcqcn/s2").exists(), r.stderr)
(e.d/"flows.txt").write_text("DAG 1\n0 0 8 3 100 4096 0 0 0\n"); r = e.run("--only", "dcqcn", "--repeats", "2-2")
check("unchanged flow_file can add repeats", r.returncode == 0 and e.b("202611/1102-p0-f/dcqcn/s2").is_dir(), r.stderr)
e.spec["flow_file"] = str(e.d/"missing.txt"); r = e.run("--tag", "m")
check("missing flow_file refused", r.returncode != 0 and "not found" in r.stderr, r.stderr)
e = Env("p0-g"); r = e.run()
m = json.loads(e.b("202611/1102-p0-g/dcqcn/s1/manifest.json").read_text())
f = e.b("202611/1102-p0-g/dcqcn/s1/raw/flow.txt")
check("without flow_file: an empty flow.txt and no hash", not f.is_symlink() and f.read_text() == "0\n" and m.get("flow_file_sha256") is None)

# ---- sport_plan: the ideal sport assignment of RC2 (FIX-028) is an input like flow_file
e = Env("p0-sp")
(e.d/"plan.txt").write_text("0 8 1 0 0 0 0 4096\n")
e.spec["sport_plan"] = str(e.d/"plan.txt"); r = e.run()
run_dir = e.b("202611/1102-p0-sp/dcqcn/s1")
m = json.loads((run_dir/"manifest.json").read_text()); c = (run_dir/"run.conf").read_text()
check("sport_plan is linked into raw/sport_plan.txt and set as SPORT_PLAN_FILE",
      r.returncode == 0 and (run_dir/"raw/sport_plan.txt").resolve() == (e.d/"plan.txt").resolve()
      and f"SPORT_PLAN_FILE {run_dir/'raw/sport_plan.txt'}" in c, r.stderr + c)
check("manifest records sport_plan and its hash", m.get("sport_plan_sha256") == hashlib.sha256((e.d/"plan.txt").read_bytes()).hexdigest())
check("CONN_OUTPUT_FILE is set by the runner", f"CONN_OUTPUT_FILE {run_dir/'raw/monitor/conn.txt'}" in c, c)
(e.d/"plan.txt").write_text("0 8 1 0 0 0 0 8192\n"); r = e.run("--only", "dcqcn", "--repeats", "2-2")
check("changed sport_plan refused", r.returncode != 0 and "sport_plan file" in r.stderr, r.stderr)
e = Env("p0-sq"); e.spec["conf"] = {"SPORT_PLAN_FILE": "x.txt"}; before = e.tree(); r = e.run()
check("SPORT_PLAN_FILE in conf refused", r.returncode != 0 and "SPORT_PLAN_FILE" in r.stderr and e.tree() == before, r.stderr)

# ---- coflow_file: the coflows of FW_SCHED 2 (FIX-030) are an input like sport_plan
e = Env("p0-cf")
(e.d/"coflows.txt").write_text("0 0\n")
e.spec["coflow_file"] = str(e.d/"coflows.txt"); r = e.run()
run_dir = e.b("202611/1102-p0-cf/dcqcn/s1")
m = json.loads((run_dir/"manifest.json").read_text()); c = (run_dir/"run.conf").read_text()
check("coflow_file is linked into raw/coflows.txt and set as COFLOW_FILE",
      r.returncode == 0 and (run_dir/"raw/coflows.txt").resolve() == (e.d/"coflows.txt").resolve()
      and f"COFLOW_FILE {run_dir/'raw/coflows.txt'}" in c and "SPORT_PLAN_FILE" not in c, r.stderr + c)
check("manifest records coflow_file and its hash, and no sport_plan",
      m.get("coflow_file_sha256") == hashlib.sha256((e.d/"coflows.txt").read_bytes()).hexdigest() and m.get("sport_plan") is None)
(e.d/"coflows.txt").write_text("0 1\n"); r = e.run("--only", "dcqcn", "--repeats", "2-2")
check("changed coflow_file refused", r.returncode != 0 and "coflow_file file" in r.stderr, r.stderr)
e = Env("p0-cg"); e.spec["conf"] = {"COFLOW_FILE": "x.txt"}; before = e.tree(); r = e.run()
check("COFLOW_FILE in conf refused", r.returncode != 0 and "COFLOW_FILE" in r.stderr and e.tree() == before, r.stderr)

# ---- tag
e = Env("p0-x"); e.run(); before = e.tree()
r = e.run("--tag", "v2")
check("--tag makes separate batch", r.returncode == 0 and e.b("202611/1102-p0-x-v2/dcqcn/s1").is_dir(), r.stderr)
check("--tag leaves old batch alone", all(e.tree()[k] == v for k, v in before.items()))
before = e.tree(); r = e.run("--tag", "v2")
check("repeat of same tag refused", r.returncode != 0 and e.tree() == before)
# id rc1-a + tag v2 and id rc1-a-v2 land on the same directory name
e = Env("rc1-a"); e.spec["cases"] = [{"name": "one"}]; e.run("--tag", "v2")
before = e.tree(); e2spec = dict(e.spec); e.exp = "rc1-a-v2"; e.spec["id"] = "rc1-a-v2"; e.spec["cases"] = [{"name": "two"}]
r = e.run()
check("id/tag name collision refused", r.returncode != 0 and "belongs to experiment rc1-a" in r.stderr and e.tree() == before, r.stderr + r.stdout)

# ---- date
e = Env("p0-x"); e.spec["cases"] = [{"name": "dcqcn"}]; e.run()
e.spec["cases"].append({"name": "hpcc"})
r = e.run("--only", "hpcc", now="2026-11-03T09:00:00")
check("next day without --date goes to a new batch", r.returncode == 0 and e.b("202611/1103-p0-x/hpcc/s1").is_dir(), r.stderr)
e = Env("p0-x"); e.spec["cases"] = [{"name": "dcqcn"}]; e.run()
e.spec["cases"].append({"name": "hpcc"}); before = e.tree()
r = e.run("--only", "hpcc", "--date", "1102", now="2026-11-03T09:00:00")
check("--date writes back to the batch", r.returncode == 0 and e.b("202611/1102-p0-x/hpcc/s1").is_dir() and not e.b("202611/1103-p0-x").exists(), r.stderr)
check("--date leaves existing run alone", all(e.tree()[k] == v for k, v in before.items()))
before = e.tree()
for bad in ("1101", "1231", "0230", "1102x", "112", "11021", "1332", "abcd", ""):
    r = e.run("--only", "hpcc", "--date", bad, now="2026-11-03T09:00:00") if bad else None
    if r: check(f"--date {bad} refused", r.returncode != 0 and e.tree() == before, r.stderr)
r = e.run("--only", "dcqcn", "--date", "1102", now="2026-11-03T09:00:00")
check("--date to an existing case refused", r.returncode != 0 and e.tree() == before)
# month and year boundaries
e = Env("p0-x"); e.spec["cases"] = [{"name": "dcqcn"}]; e.run(now="2026-11-30T23:00:00")
check("month folder from run date", e.b("202611/1130-p0-x/dcqcn/s1").is_dir())
e.spec["cases"].append({"name": "hpcc"})
r = e.run("--only", "hpcc", "--date", "1130", now="2026-12-01T01:00:00")
check("--date across a month", r.returncode == 0 and e.b("202611/1130-p0-x/hpcc/s1").is_dir(), r.stderr)
e = Env("p0-x"); e.spec["cases"] = [{"name": "dcqcn"}]; e.run(now="2026-12-31T23:00:00")
check("december folder", e.b("202612/1231-p0-x/dcqcn/s1").is_dir())
e.spec["cases"].append({"name": "hpcc"})
r = e.run("--only", "hpcc", "--date", "1231", now="2027-01-01T01:00:00")
check("--date across a year", r.returncode == 0 and e.b("202612/1231-p0-x/hpcc/s1").is_dir(), r.stderr)
e = Env("p0-x"); e.run(now="2026-11-02T10:00:00"); e.run(now="2027-11-02T10:00:00")
check("same date in another year does not collide", e.b("202611/1102-p0-x").is_dir() and e.b("202711/1102-p0-x").is_dir())
e = Env("p0-x"); e.spec["cases"] = [{"name": "dcqcn"}]; e.run(tag := "--tag", "v2")
e.spec["cases"].append({"name": "hpcc"})
r = e.run("--only", "hpcc", "--tag", "v2", "--date", "1102", now="2026-11-04T01:00:00")
check("--date with --tag", r.returncode == 0 and e.b("202611/1102-p0-x-v2/hpcc/s1").is_dir(), r.stderr)
# midnight: clock jumps 40 s per read, starting 20 s before midnight
e = Env("p0-x", repeats=3); r = e.run(now="2026-11-02T23:59:40", tick=40)
dirs = sorted(str(p.relative_to(e.root)) for p in e.root.glob("*/*"))
check("command crossing midnight stays in one batch", dirs == ["202611/1102-p0-x"], str(dirs))
m = json.loads(e.b("202611/1102-p0-x/hpcc/s3/manifest.json").read_text())
check("and the manifest really ends after midnight", m["ended"].startswith("2026-11-03"), m["ended"])

# ---- force
e = Env("p0-x"); e.run(); dc = e.b("202611/1102-p0-x/dcqcn"); old = snap(dc/"s1")
r = e.run("--force", "--only", "dcqcn", now="2026-11-02T11:00:00")
oldname = dc/"s1.old-20261102-110000"
check("--force keeps old data under .old", r.returncode == 0 and oldname.is_dir() and snap(oldname) == old, r.stderr)
check("--force writes a fresh s1", (dc/"s1/manifest.json").is_file() and snap(dc/"s1") != old)
e.spec["cases"][0]["conf"] = {"CC_MODE": 9}
r = e.run("--force", now="2026-11-02T12:00:00")
check("--force all cases with new settings works", r.returncode == 0, r.stderr)
e.spec["cases"][0]["conf"] = {"CC_MODE": 1}
r = e.run("--force", "--only", "dcqcn", now="2026-11-02T13:00:00")
check("--force of the case whose own settings changed is allowed", r.returncode == 0, r.stderr)
e.spec["conf"] = {"MON_END": 7}; before = e.tree()
r = e.run("--force", "--only", "dcqcn", now="2026-11-02T14:00:00")
check("--force of one case cannot split the batch: other case still has old shared conf", r.returncode != 0 and "hpcc/s1" in r.stderr and e.tree() == before, r.stderr)
r = e.run("--force", now="2026-11-02T15:00:00")
check("--force of all cases with new shared conf ignores .old runs", r.returncode == 0, r.stderr)
check("all old generations kept", len(list(dc.glob("s1.old-*"))) == 4, str(list(dc.glob("s1.old-*"))))

# ---- repeats
e = Env("p0-x"); e.spec["cases"] = [{"name": "dcqcn"}]; e.run("--repeats", "5")
check("--repeats 5 is s1..s5", sorted(p.name for p in e.b("202611/1102-p0-x/dcqcn").iterdir()) == [f"s{i}" for i in range(1, 6)])
r = e.run("--repeats", "6-7")
check("--repeats 6-7 extends", r.returncode == 0 and e.b("202611/1102-p0-x/dcqcn/s7").is_dir(), r.stderr)
before = e.tree(); r = e.run("--repeats", "7")
check("--repeats 7 refused, s1..s7 exist", r.returncode != 0 and e.tree() == before)
for bad in ("0", "abc", "5-4", "1,3", "-1", "1-", "0-3", "2.5"):
    r = e.run(f"--repeats={bad}")
    check(f"--repeats {bad} refused", r.returncode != 0 and e.tree() == before, r.stderr)
e = Env("p0-x", repeats=3); e.spec["cases"] = [{"name": "dcqcn"}]; e.run()
check("spec repeats: 3 gives 3 runs", e.b("202611/1102-p0-x/dcqcn/s3").is_dir() and not e.b("202611/1102-p0-x/dcqcn/s4").exists())
for key, val, needle in (("repeats", 0, "positive"), ("repeats", "1-5", "positive"), ("repeats", True, "positive"), ("repeats", 2.5, "positive"),
                         ("seeds", 5, "unknown keys"), ("repeat", 5, "unknown keys")):
    e = Env("p0-x", **{key: val}); r = e.run()
    check(f"spec {key}: {val} refused", r.returncode != 0 and needle in r.stderr and not list(e.root.iterdir()), r.stderr)

# ---- names
for bad_id in ("P0-00-x", "p0", "x-y", "rc4-a", "rc1-", "rc1-A", "rc1-a b", "rc1-a/b", "rc1-..", "../x"):
    e = Env(bad_id); r = e.run()
    check(f"id {bad_id!r} refused", r.returncode != 0 and not list(e.root.iterdir()), r.stderr)
for good_id in ("p0-a", "rc1-cc-baseline", "rc2-x_1", "rc3-y", "je-all"):
    e = Env(good_id); r = e.run()
    check(f"id {good_id!r} accepted", r.returncode == 0, r.stderr)
e = Env("p0-x"); e.spec["id"] = "p0-y"; r = e.run()
check("id differs from argument refused", r.returncode != 0 and "differs" in r.stderr)
for bad_case in ("../evil", "a/b", ".hidden", "A", "a b", "", 1, None, "s1.old-1"):
    e = Env("p0-x"); e.spec["cases"] = [{"name": bad_case}]; r = e.run()
    check(f"case {bad_case!r} refused", r.returncode != 0 and not list(e.root.iterdir()) and not (e.root.parent/"evil").exists(), r.stderr)
e = Env("p0-x"); e.spec["cases"] = [{"name": "a"}, {"name": "a"}]; r = e.run(); check("duplicate case refused", r.returncode != 0)
e = Env("p0-x"); e.spec["cases"] = [{"name": "a", "cc": 1}]; r = e.run(); check("unknown case key refused", r.returncode != 0 and "unknown keys" in r.stderr)
e = Env("p0-x")
for bad_tag in ("../x", "a/b", "V2", "a b", "-x", "a.b"):
    r = e.run(f"--tag={bad_tag}")
    check(f"tag {bad_tag!r} refused", r.returncode != 0 and not list(e.root.iterdir()), r.stderr)

# ---- input errors touch nothing
e = Env("p0-x"); e.run(); before = e.tree()
e.spec["topology"] = "/nope"; r = e.run("--force"); check("bad topology with --force changes nothing", r.returncode != 0 and e.tree() == before, r.stderr)
e.spec["topology"] = str(e.d/"topo"); e.spec["conf"] = {"QLEN_MON_FILE": "/x"}; r = e.run("--force"); check("runner-owned key changes nothing", r.returncode != 0 and e.tree() == before)
del e.spec["conf"]
r = e.run("--dry-run", "--tag", "zz"); check("dry run creates nothing", r.returncode == 0 and e.tree() == before and "new" in r.stdout, r.stderr)
r = e.run("--dry-run"); check("dry run reports exists", "exists" in r.stdout)
e.spec["conf"] = {"MON_END": 5}; r = e.run("--dry-run"); check("dry run shows conflicts", "cannot join" in r.stdout and e.tree() == before, r.stdout)
del e.spec["conf"]
r = e.run(allow=False, now="2026-11-09T10:00:00")
check("dirty tree refuses a formal run and creates nothing", r.returncode != 0 and "uncommitted" in r.stderr and e.tree() == before, r.stderr)

# ---- status recording in the new location
for mode, status in (("crash", "crashed"), ("incomplete", "incomplete")):
    e = Env("p0-x"); e.spec["cases"] = [{"name": "a"}]; r = e.run(mode=mode)
    m = json.loads(e.b("202611/1102-p0-x/a/s1/manifest.json").read_text())
    check(f"{mode} recorded as {status}, rc != 0", m["status"] == status and r.returncode != 0)
e = Env("p0-x", timeout_s=1); e.spec["cases"] = [{"name": "a"}]; r = e.run(mode="hang")
m = json.loads(e.b("202611/1102-p0-x/a/s1/manifest.json").read_text()); check("timeout recorded", m["status"] == "timeout")
e = Env("p0-x"); e.spec["cases"] = [{"name": "a"}, {"name": "b"}]
c, env = e.cmd("--jobs", "2", mode="hang"); p = subprocess.Popen(c, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE); time.sleep(2.5); p.send_signal(signal.SIGINT); p.wait(30)
ms = [json.loads(e.b(f"202611/1102-p0-x/{n}/s1/manifest.json").read_text())["status"] for n in "ab"]
check("Ctrl-C keeps every run, recorded interrupted", ms == ["interrupted"]*2, str(ms))
r = e.run(); check("interrupted run still blocks re-running", r.returncode != 0 and "already exist" in r.stderr)
r = e.run("--force", now="2026-11-02T11:00:00"); check("--force retires the interrupted run", r.returncode == 0 and e.b("202611/1102-p0-x/a/s1.old-20261102-110000/raw/out.dat").is_file(), r.stderr)

# ---- concurrency
e = Env("p0-x"); e.spec["cases"] = [{"name": "a"}]; e.spec["cases"].append({"name": "b"})
ca, ea = e.cmd("--only", "a", mode="slow"); cb, eb = e.cmd("--only", "b", mode="slow")
pa = subprocess.Popen(ca, env=ea, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
pb = subprocess.Popen(cb, env=eb, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
pa.wait(); pb.wait()
check("two commands, different cases, same batch", pa.returncode == 0 and pb.returncode == 0 and e.b("202611/1102-p0-x/a/s1").is_dir() and e.b("202611/1102-p0-x/b/s1").is_dir())
e = Env("p0-x"); e.spec["cases"] = [{"name": "a"}]
ps = [subprocess.Popen(e.cmd(mode="slow")[0], env=e.cmd(mode="slow")[1], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(4)]
rc = [p.wait() for p in ps]
out = e.b("202611/1102-p0-x/a/s1/raw/out.dat").read_text().splitlines()
check("four commands racing for one run: exactly one wins", sorted(rc).count(0) == 1 and len(out) == 3, str(rc))

# ---- SEED and simulator fingerprint (2026-11-02)
e = Env("p0-seed"); r = e.run("--repeats", "3")
confs = [e.b(f"202611/1102-p0-seed/dcqcn/s{i}/run.conf").read_text().splitlines() for i in (1, 2, 3)]
check("run.conf of sN has exactly one SEED N", all(c.count(f"SEED {i}") == 1 and sum(l.startswith("SEED") for l in c) == 1 for i, c in zip((1, 2, 3), confs)), str(r.stderr))
ms = [json.loads(e.b(f"202611/1102-p0-seed/hpcc/s{i}/manifest.json").read_text()) for i in (1, 2, 3)]
check("manifest seed follows repeat", [m["seed"] for m in ms] == [1, 2, 3])
r = e.run("--repeats", "4-5")
check("--repeats 4-5 gives SEED 4 and 5", "SEED 4" in e.b("202611/1102-p0-seed/dcqcn/s4/run.conf").read_text() and "SEED 5" in e.b("202611/1102-p0-seed/dcqcn/s5/run.conf").read_text(), r.stderr)
for where in ("spec", "case"):
    e = Env("p0-seedx")
    if where == "spec": e.spec["conf"] = {"SEED": 3}
    else: e.spec["cases"][0]["conf"]["SEED"] = 3
    before = e.tree(); r = e.run()
    check(f"SEED in {where} conf is refused, nothing written", r.returncode != 0 and "SEED is set by the runner" in r.stderr and e.tree() == before, r.stderr)
sys.path.insert(0, str(ROOT / "SimAI-exp/tools"))
code = f"""
import sys; sys.path.insert(0, '{ROOT / "SimAI-exp/tools"}')
import run_experiment as R; from pathlib import Path
p = Path(sys.argv[1]); print(R.simulator_sha256(p)); print(R.sha256(p))
"""
real = str(ROOT / "SimAI/bin/SimAI_simulator")
o = subprocess.run([sys.executable, "-c", code, real], capture_output=True, text=True).stdout.split()
check("fingerprint of the real simulator includes more than the binary", len(o) == 2 and o[0] != o[1], str(o))
libdir = Path(tempfile.mkdtemp(dir=TMP, prefix="t_lib")); src = Path(real).resolve().parents[1] / "lib"
for so in src.glob("libns3*.so"): shutil.copy(so, libdir / so.name)
env = {**os.environ, "LD_LIBRARY_PATH": str(libdir)}
f1 = subprocess.run([sys.executable, "-c", code, real], capture_output=True, text=True, env=env).stdout.split()
victim = next(libdir.glob("libns3.36.1-point-to-point*.so")); victim.write_bytes(victim.read_bytes() + b"\0")
f2 = subprocess.run([sys.executable, "-c", code, real], capture_output=True, text=True, env=env).stdout.split()
check("changing only an ns-3 library changes the fingerprint, not the binary hash", f1[0] == o[0] and f2[0] != f1[0] and f2[1] == f1[1], f"{f1} {f2}")
shutil.rmtree(libdir)
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
