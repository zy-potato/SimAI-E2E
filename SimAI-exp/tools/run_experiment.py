#!/usr/bin/env python3
"""Run one experiment defined by SimAI-exp/experiments/<exp-id>/spec.yaml.

One command creates every directory it needs:

    SimAI-runs/<YYYYMM>/<MMDD>-<exp-id>[-<tag>]/<case>/s<repeat>/

The date is the day the command started. A dated directory is one batch: the runs in it are
meant to be compared, so they must come from the same experiment, simulator and settings.
Each run contains:

    manifest.json   how the run was produced and how it ended
    run.conf        the configuration the simulator actually read
    raw/monitor/    qlen.csv bw.csv rate.csv cnp.csv pfc.csv ports.csv meta.csv
    raw/            fct.txt mix.tr send.txt stdout.log ncclFlowModel_*.csv

Existing data is never overwritten:
    (default)   refuse the whole command if any of its runs already exists
    --only x    add a case that has not run yet to the batch of that day
    --date 1102 add to the existing batch of an earlier day
    --tag v2    start a separate batch, <MMDD>-<exp-id>-v2
    --force     rename the old run to s<repeat>.old-<time>, then run

Formal runs require clean repositories and a simulator built after the last source
change; --allow-dirty lifts this for debugging and is recorded in the manifest.
"""
import argparse
import datetime
import functools
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
EXP_DIR = ROOT / "SimAI-exp"
SIMULATOR = ROOT / "SimAI" / "bin" / "SimAI_simulator"
REPOS = {"root": ROOT, "simai": ROOT / "SimAI", "ns3": ROOT / "SimAI" / "ns-3-alibabacloud",
         "simccl": ROOT / "SimAI" / "SimCCL"}
SOURCE_DIRS = [ROOT / "SimAI/astra-sim-alibabacloud/astra-sim/network_frontend/ns3",
               ROOT / "SimAI/astra-sim-alibabacloud/astra-sim/workload",
               ROOT / "SimAI/astra-sim-alibabacloud/astra-sim/system",
               ROOT / "SimAI/SimCCL/src/mock/v2.30",
               ROOT / "SimAI/ns-3-alibabacloud/simulation/src/point-to-point/model"]
MIN_FREE_BYTES = 5 * 1024 ** 3
EXP_ID = re.compile(r"(p0|rc1|rc2|rc3|je)-[a-z0-9][a-z0-9_-]*")
NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
SPEC_KEYS = {"id", "topology", "workload", "flow_file", "sport_plan", "coflow_file", "conf_template", "conf_files", "threads", "timeout_s", "repeats", "env", "conf",
             "cases"}
CASE_KEYS = {"name", "topology", "workload", "flow_file", "sport_plan", "coflow_file", "conf_files", "threads", "timeout_s", "env", "conf"}
# The runner owns these keys so that every run has the same file layout.
OUTPUT_KEYS = {
    "FLOW_FILE": "flow.txt",
    "TRACE_FILE": "trace.txt",
    "TRACE_OUTPUT_FILE": "mix.tr",
    "FCT_OUTPUT_FILE": "fct.txt",
    "PFC_OUTPUT_FILE": "monitor/pfc.csv",
    "QLEN_MON_FILE": "monitor/qlen.csv",
    "BW_MON_FILE": "monitor/bw.csv",
    "RATE_MON_FILE": "monitor/rate.csv",
    "CNP_MON_FILE": "monitor/cnp.csv",
    "PORT_MON_FILE": "monitor/ports.csv",
    "META_MON_FILE": "monitor/meta.csv",
    "CONN_OUTPUT_FILE": "monitor/conn.txt",  # FIX-028: every connection's QPs and bytes (the input of a sport plan)
}
# Input files given by spec keys, linked into raw/ and hashed like flow_file, and set as these conf keys:
# sport_plan (FIX-028, RC2 ideal sport assignment), coflow_file (FIX-030, Sincronia-style coflow ordering).
INPUT_FILES = {"sport_plan": ("SPORT_PLAN_FILE", "sport_plan.txt"), "coflow_file": ("COFLOW_FILE", "coflows.txt")}
INPUT_KEYS = {key for key, _ in INPUT_FILES.values()}


def die(msg):
    sys.exit(f"error: {msg}")


@functools.lru_cache(maxsize=None)
def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@functools.lru_cache(maxsize=None)
def simulator_sha256(simulator):
    """The binary holds only the front end; the ns-3 models are in the libns3 libraries it loads."""
    out = subprocess.run(["ldd", str(simulator)], capture_output=True, text=True).stdout
    parts = [f"{simulator.name} {sha256(simulator)}"]
    for line in out.splitlines():
        words = line.split()
        if words and words[0].startswith("libns3"):
            if len(words) < 3 or not Path(words[2]).is_file():
                die(f"simulator cannot load {words[0]}; rebuild it with SimAI/scripts/build.sh -c ns3")
            parts.append(f"{words[0]} {sha256(words[2])}")
    return hashlib.sha256("\n".join(sorted(parts)).encode()).hexdigest()


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def repo_state(path):
    def git(*args):
        return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, check=True).stdout

    status = git("status", "--porcelain", "--", ".", ":(exclude)SimAI-runs")
    return {"commit": git("rev-parse", "HEAD").strip(), "dirty": bool(status.strip()), "changes": status.splitlines()[:50]}


def stale_sources(simulator):
    built = simulator.stat().st_mtime
    newer = [p for d in SOURCE_DIRS for p in d.iterdir() if p.is_file() and p.stat().st_mtime > built]
    return [str(p.relative_to(ROOT)) for p in newer]


def resolve_input(value, what):
    path = Path(value)
    path = path if path.is_absolute() else EXP_DIR / path
    if not path.is_file():
        die(f"{what} not found: {path}")
    return path


def read_conf_file(path):
    """KEY value lines of a conf file such as configs/cc/hpcc.conf; blank lines and # comments are skipped."""
    values = {}
    for line in path.read_text().splitlines():
        words = line.split("#", 1)[0].split()
        if words:
            values[words[0]] = " ".join(words[1:])
    return values


def parse_repeats(text):
    """5 means s1 to s5; 4-5 means s4 and s5."""
    match = re.fullmatch(r"([1-9]\d*)(?:-([1-9]\d*))?", text)
    if not match or (match[2] and int(match[2]) < int(match[1])):
        die(f"--repeats must look like 5 (s1 to s5) or 4-5 (s4 and s5), not {text}")
    return list(range(int(match[1]), int(match[2]) + 1)) if match[2] else list(range(1, int(match[1]) + 1))


def check_spec(spec, exp_id):
    if spec.get("id") != exp_id:
        die(f"id in spec.yaml ({spec.get('id')}) differs from the directory name ({exp_id})")
    if not EXP_ID.fullmatch(exp_id):
        die(f"bad experiment id {exp_id}: use <stage>-<name> in lower case, stage is p0, rc1, rc2, rc3 or je")
    unknown = set(spec) - SPEC_KEYS
    if unknown:
        die(f"unknown keys in spec.yaml: {', '.join(sorted(unknown))}; allowed: {', '.join(sorted(SPEC_KEYS))}")
    repeats = spec.get("repeats", 1)
    if type(repeats) is not int or repeats < 1:
        die(f"repeats in spec.yaml must be a positive integer, not {repeats}")
    cases = spec.get("cases") or die("spec.yaml has no cases")
    for case in cases:
        unknown = set(case) - CASE_KEYS
        if unknown:
            die(f"unknown keys in case {case.get('name')}: {', '.join(sorted(unknown))}")
        if not (isinstance(case.get("name"), str) and NAME.fullmatch(case["name"])):
            die(f"bad case name {case.get('name')}: use lower case letters, digits, - and _")
    names = [c["name"] for c in cases]
    if len(names) != len(set(names)):
        die("case names must be unique")


def batch_dir(runs_root, exp_id, args, now):
    """The directory of this command's batch; --date must name a batch that already exists."""
    day = now.date()
    if args.date:
        try:
            if not re.fullmatch(r"\d{4}", args.date):
                raise ValueError
            day = datetime.datetime.strptime(f"{now.year}{args.date}", "%Y%m%d").date()
        except ValueError:
            die(f"--date must be a real date written as MMDD, not {args.date}")
        # A date that has not happened yet this year can only mean last year.
        if day > now.date():
            day = day.replace(year=day.year - 1)
    name = f"{day:%m%d}-{exp_id}" + (f"-{args.tag}" if args.tag else "")
    path = runs_root / f"{day:%Y%m}" / name
    if args.date and not path.is_dir():
        found = sorted(str(p.relative_to(runs_root)) for p in runs_root.glob(f"*/*-{exp_id}*") if p.is_dir())
        die(f"--date adds to an existing batch, and {path} does not exist; existing: {', '.join(found) or 'none'}")
    return path


def batch_conflicts(batch, runs, exp_id, spec, tag, simulator, replaced):
    """Why the new runs must not join this batch. Results in one batch are compared with each other."""
    def shared(s):
        return {k: v for k, v in s.items() if k not in ("cases", "repeats")}

    conflicts = []
    for path in sorted(batch.glob("*/s*/manifest.json")):
        if not re.fullmatch(r"s\d+", path.parent.name) or path.parent in replaced:
            continue
        where = path.parent.relative_to(batch)
        try:
            old = json.loads(path.read_text())
        except ValueError:
            conflicts.append(f"{where}: manifest.json cannot be read")
            continue
        if old.get("exp_id") != exp_id or old.get("tag") != tag:
            conflicts.append(f"{where}: belongs to experiment {old.get('exp_id')}, tag {old.get('tag')}")
            continue
        if old.get("simulator_sha256") != simulator_sha256(simulator):
            conflicts.append(f"{where}: was run with a different simulator (binary or ns-3 libraries)")
        if shared(old.get("spec", {})) != shared(spec):
            conflicts.append(f"{where}: was run with different settings in spec.yaml")
        if old.get("conf_template_sha256") != runs[0].conf_template_sha:
            conflicts.append(f"{where}: was run with a different conf template")
        for r in runs:
            same_case = old.get("case") == r.case["name"]
            if same_case and old.get("case_settings") != r.case:
                conflicts.append(f"{where}: case {r.case['name']} has different settings now")
            if same_case and old.get("conf_inputs_sha256") != r.conf_inputs:
                conflicts.append(f"{where}: the conf template or conf_files of case {r.case['name']} changed")
            for key, value in (("topology", r.topology), ("workload", r.workload), ("flow_file", r.flow_file),
                               *((k, r.inputs[k]) for k in INPUT_FILES)):
                overridden = key in old.get("case_settings", {}) or key in r.case
                if (same_case or not overridden) and old.get(f"{key}_sha256") != (sha256(value) if value else None):
                    conflicts.append(f"{where}: {key} file differs from the one used by {r.case['name']}")
    return list(dict.fromkeys(conflicts))


def render_conf(template, overrides, raw_dir):
    """Replace or append the keys of the template; everything else stays as written."""
    for key in overrides:
        if key in OUTPUT_KEYS or key in INPUT_KEYS:
            die(f"{key} is set by the runner and cannot be overridden")
    values = {k: str(v) for k, v in overrides.items()}
    values.update({k: str(raw_dir / v) for k, v in OUTPUT_KEYS.items()})
    lines = []
    for line in template.read_text().splitlines():
        words = line.split()
        if words and words[0] in values:
            lines.append(f"{words[0]} {values.pop(words[0])}")
        else:
            lines.append(line)
    lines.extend(f"{k} {v}" for k, v in values.items())
    return "\n".join(lines) + "\n"


class Run:
    def __init__(self, args, spec, case, repeat, batch, runs_root, repos, simulator):
        self.spec, self.case, self.repeat = spec, case, repeat
        self.dir = batch / case["name"] / f"s{repeat}"
        self.run_id = str(self.dir.relative_to(runs_root))
        self.raw = self.dir / "raw"
        self.simulator = simulator
        self.repos = repos
        self.args = args
        # Everything that can be wrong with the inputs fails here, before any directory is touched.
        # Later sources win: template < conf_files (spec's, then the case's) < spec conf < case conf.
        files = []
        for where in (spec, case):
            listed = where.get("conf_files", [])
            if not (isinstance(listed, list) and all(isinstance(f, str) for f in listed)):
                die(f"conf_files must be a list of paths, not {listed}")
            files += [resolve_input(f, "conf_files") for f in listed]
        conf = {}
        for path in files:
            conf.update(read_conf_file(path))
        conf.update({**spec.get("conf", {}), **case.get("conf", {})})
        if "SEED" in conf:
            die("SEED is set by the runner from the repeat number (sN runs with SEED N)")
        conf["SEED"] = repeat
        # FIX-028 sport_plan (RC2 ideal sport assignment), FIX-030 coflow_file (docs/s4-baselines.md sections 6, 9)
        self.inputs = {}
        for key in INPUT_FILES:
            value = case.get(key, spec.get(key))
            self.inputs[key] = resolve_input(value, key) if value else None
        if any(k in INPUT_KEYS for k in conf):
            die(f"{sorted(INPUT_KEYS)} are set by the runner (use {', '.join(INPUT_FILES)})")
        template = resolve_input(spec.get("conf_template", ""), "conf_template")
        self.conf_template_sha = sha256(template)
        self.conf_inputs = {str(f): sha256(f) for f in [template] + files}
        self.conf_text = render_conf(template, conf, self.raw)
        for key, (conf_key, name) in INPUT_FILES.items():
            if self.inputs[key]:
                self.conf_text += f"{conf_key} {self.raw / name}\n"
        if "ENABLE_MONITOR 1" in self.conf_text and "MON_END" not in self.conf_text:
            die("MON_END must be set when the monitors are enabled")
        self.conf_path = self.dir / "run.conf"
        self.topology = resolve_input(case.get("topology", spec.get("topology", "")), "topology")
        self.workload = resolve_input(case.get("workload", spec.get("workload", "")), "workload")
        # Optional injected flows (FIX-014/020), e.g. inference traffic from workloads/generators/infer_flows.py
        flow_file = case.get("flow_file", spec.get("flow_file"))
        self.flow_file = resolve_input(flow_file, "flow_file") if flow_file else None
        self.env = {str(k): str(v) for k, v in {**spec.get("env", {}), **case.get("env", {})}.items()}
        self.threads = int(case.get("threads", spec.get("threads", 1)))
        self.timeout = int(case.get("timeout_s", spec.get("timeout_s", 3600)))

    def prepare(self):
        # exist_ok=False is the last line of defence against overwriting data.
        try:
            self.dir.mkdir(parents=True)
        except FileExistsError:
            die(f"{self.dir} appeared while preparing; nothing in it was changed")
        (self.raw / "monitor").mkdir(parents=True)
        for key, (_, name) in INPUT_FILES.items():
            if self.inputs[key]:
                (self.raw / name).symlink_to(self.inputs[key])
        if self.flow_file:     # linked, not copied (inference flow files reach 100+ MB); its hash is in the manifest
            (self.raw / "flow.txt").symlink_to(self.flow_file)
        else:
            (self.raw / "flow.txt").write_text("0\n")
        (self.raw / "trace.txt").write_text("0\n")
        self.conf_path.write_text(self.conf_text)
        spec = self.spec
        self.command = [str(self.simulator), "-t", str(self.threads), "-w", str(self.workload),
                        "-n", str(self.topology), "-c", str(self.conf_path)]
        self.manifest = {
            "exp_id": spec["id"], "run_id": self.run_id, "case": self.case["name"], "repeat": self.repeat,
            "seed": self.repeat, "tag": self.args.tag, "status": "prepared",
            "started": datetime.datetime.now().isoformat(timespec="seconds"), "host": socket.gethostname(),
            "command": self.command, "env": self.env, "cwd": str(self.raw), "timeout_s": self.timeout,
            "allow_dirty": self.args.allow_dirty, "repos": self.repos,
            "simulator_sha256": simulator_sha256(self.simulator), "topology_sha256": sha256(self.topology),
            "workload_sha256": sha256(self.workload), "conf_template_sha256": self.conf_template_sha,
            "flow_file": str(self.flow_file) if self.flow_file else None,
            "flow_file_sha256": sha256(self.flow_file) if self.flow_file else None,
            **{k: (str(v) if v else None) for k, v in self.inputs.items()},
            **{f"{k}_sha256": (sha256(v) if v else None) for k, v in self.inputs.items()},
            "conf_inputs_sha256": self.conf_inputs,
            "spec": spec, "case_settings": self.case,
        }
        write_json(self.dir / "manifest.json", self.manifest)

    def execute(self, stop):
        start = time.time()
        self.manifest["status"] = "running"
        write_json(self.dir / "manifest.json", self.manifest)
        rc, status = None, None
        with open(self.raw / "stdout.log", "w") as log:
            proc = subprocess.Popen(self.command, cwd=self.raw, stdout=log, stderr=subprocess.STDOUT,
                                    env={**os.environ, **self.env}, start_new_session=True)
            while rc is None:
                try:
                    rc = proc.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    if stop["flag"] or time.time() - start > self.timeout:
                        status = "interrupted" if stop["flag"] else "timeout"
                        os.killpg(proc.pid, signal.SIGKILL)
                        rc = proc.wait()
        # rc 0: the workload finished; rc 2: the event queue drained before it did.
        status = status or {0: "finished", 2: "incomplete"}.get(rc, "crashed")
        self.manifest.update(status=status, returncode=rc, wall_s=round(time.time() - start, 1),
                             ended=datetime.datetime.now().isoformat(timespec="seconds"),
                             notes=self.check_outputs(status),
                             outputs={str(p.relative_to(self.raw)): p.stat().st_size
                                      for p in sorted(self.raw.rglob("*")) if p.is_file()})
        write_json(self.dir / "manifest.json", self.manifest)
        return self

    def check_outputs(self, status):
        notes = []
        meta_path = self.raw / "monitor" / "meta.csv"
        if not meta_path.exists():
            return notes
        meta = dict(line.split(",", 1) for line in meta_path.read_text().splitlines()[1:])
        if not meta and status in ("finished", "incomplete"):
            notes.append("meta.csv is empty")
        if meta and meta["status"] != status:
            notes.append(f"meta.csv says {meta['status']}, process says {status}")
        if meta and int(meta["qlen_last_tick_ns"]) + int(meta["qlen_interval_ns"]) > int(meta["mon_end_ns"]) \
                and int(meta["end_ns"]) > int(meta["mon_end_ns"]):
            notes.append("MON_END was reached before the workload finished; the monitor files cover only part of the run")
        return notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exp_id", help="directory name under SimAI-exp/experiments")
    ap.add_argument("--only", help="comma separated case names")
    ap.add_argument("--repeats", help="5 runs s1 to s5, 4-5 runs s4 and s5; default: repeats in spec.yaml, else 1")
    ap.add_argument("--tag", help="start a separate batch named <MMDD>-<exp-id>-<tag>")
    ap.add_argument("--date", help="MMDD of an existing batch to add to; default: today")
    ap.add_argument("--force", action="store_true", help="rename existing runs to s<repeat>.old-<time>, then run")
    ap.add_argument("--allow-dirty", action="store_true", help="allow uncommitted changes or a stale simulator (debugging only)")
    ap.add_argument("--jobs", type=int, default=1, help="number of simulations running at the same time")
    ap.add_argument("--dry-run", action="store_true", help="print the planned runs and exit")
    ap.add_argument("--runs-root", default=str(ROOT / "SimAI-runs"), help=argparse.SUPPRESS)
    ap.add_argument("--simulator", default=str(SIMULATOR), help=argparse.SUPPRESS)
    ap.add_argument("--spec", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.tag and not NAME.fullmatch(args.tag):
        die("--tag may only contain lower case letters, digits, - and _")
    # Read the clock once: a batch that runs past midnight stays in one directory.
    now = datetime.datetime.now()

    spec_path = Path(args.spec) if args.spec else EXP_DIR / "experiments" / args.exp_id / "spec.yaml"
    if not spec_path.is_file():
        die(f"no such experiment: {spec_path}")
    spec = yaml.safe_load(spec_path.read_text())
    check_spec(spec, args.exp_id)
    cases = spec["cases"]
    names = [c["name"] for c in cases]
    if args.only:
        wanted = args.only.split(",")
        for name in wanted:
            if name not in names:
                die(f"no such case: {name}; available: {', '.join(names)}")
        cases = [c for c in cases if c["name"] in wanted]
    repeats = parse_repeats(args.repeats or str(spec.get("repeats", 1)))

    simulator = Path(args.simulator)
    runs_root = Path(args.runs_root)
    if not simulator.is_file():
        die(f"simulator not found: {simulator}; build it with SimAI/scripts/build.sh -c ns3")
    repos = {name: repo_state(path) for name, path in REPOS.items()}
    batch = batch_dir(runs_root, args.exp_id, args, now)
    runs = [Run(args, spec, case, repeat, batch, runs_root, repos, simulator) for case in cases for repeat in repeats]

    existing = [r for r in runs if r.dir.exists()]
    replaced = {r.dir for r in existing} if args.force else set()
    conflicts = batch_conflicts(batch, runs, args.exp_id, spec, args.tag, simulator, replaced)
    if args.dry_run:
        for r in runs:
            print(("exists  " if r.dir.exists() else "new     ") + str(r.dir))
        for conflict in conflicts:
            print(f"cannot join this batch: {conflict}")
        return
    if existing and not args.force:
        fresh = [c["name"] for c in cases if not any(r.case is c and r.dir.exists() for r in runs)]
        hint = f"use --only {','.join(fresh)} to run only the cases that have not run yet, " if fresh else "use "
        die("these runs already exist, nothing was run or changed:\n  "
            + "\n  ".join(str(r.dir) for r in existing)
            + f"\n{hint}--tag <name> to start a separate batch, or --force to rename them to s<repeat>.old-<time>")
    if conflicts:
        die("these runs are in the same batch and would no longer be comparable, nothing was run or changed:\n  "
            + "\n  ".join(conflicts) + "\nuse --tag <name> to start a separate batch")
    dirty = [name for name, state in repos.items() if state["dirty"]]
    stale = stale_sources(simulator)
    if not args.allow_dirty:
        if dirty:
            die(f"uncommitted changes in: {', '.join(dirty)}; commit them, or use --allow-dirty for a debugging run")
        if stale:
            die("simulator is older than these sources, rebuild it first:\n  " + "\n  ".join(stale))
    if shutil.disk_usage(runs_root.parent).free < MIN_FREE_BYTES:
        die(f"less than {MIN_FREE_BYTES // 1024 ** 3} GB free; a full disk would silently truncate the output files")

    stamp = now.strftime("%Y%m%d-%H%M%S")
    for r in existing:
        target = r.dir.with_name(f"{r.dir.name}.old-{stamp}")
        if target.exists():
            die(f"{target} already exists")
        r.dir.rename(target)
        print(f"kept old data: {target}")
    for r in runs:
        r.prepare()

    print(f"results: {batch}")
    stop = {"flag": False}

    def handle(signum, frame):
        stop["flag"] = True

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    with ThreadPoolExecutor(args.jobs) as pool:
        finished = list(pool.map(lambda r: r.execute(stop), runs))
    failed = 0
    for r in finished:
        m = r.manifest
        failed += m["status"] != "finished"
        print(f"{m['status']:<12}{m['wall_s']:>9.1f}s  {r.dir}")
        for note in m["notes"]:
            print(f"    note: {note}")
    if failed:
        sys.exit(f"{failed} of {len(finished)} runs did not finish; their data and manifests were kept")


if __name__ == "__main__":
    main()
