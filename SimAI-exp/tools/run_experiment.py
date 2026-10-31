#!/usr/bin/env python3
"""Run one experiment defined by SimAI-exp/experiments/<exp-id>/spec.yaml.

Every run gets SimAI-runs/<exp-id>/<run-id>/ with run-id = <case>_s<seed>[_<tag>]:

    manifest.json   how the run was produced and how it ended
    run.conf        the configuration the simulator actually read
    raw/monitor/    qlen.csv bw.csv rate.csv cnp.csv pfc.csv ports.csv meta.csv
    raw/            fct.txt mix.tr send.txt stdout.log ncclFlowModel_*.csv

Existing data is never overwritten:
    (default)   refuse the whole batch if any run directory already exists
    --tag v2    write to <case>_s<seed>_v2 and leave the old directory alone
    --force     rename the old directory to <run-id>.old-<time>, then run

Formal runs require clean repositories and a simulator built after the last source
change; --allow-dirty lifts this for debugging and is recorded in the manifest.
"""
import argparse
import datetime
import hashlib
import json
import os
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
REPOS = {"root": ROOT, "simai": ROOT / "SimAI", "ns3": ROOT / "SimAI" / "ns-3-alibabacloud"}
SOURCE_DIRS = [ROOT / "SimAI/astra-sim-alibabacloud/astra-sim/network_frontend/ns3",
               ROOT / "SimAI/ns-3-alibabacloud/simulation/src/point-to-point/model"]
MIN_FREE_BYTES = 5 * 1024 ** 3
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
}


def die(msg):
    sys.exit(f"error: {msg}")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def parse_seeds(text):
    seeds = []
    for part in str(text).split(","):
        low, _, high = part.partition("-")
        seeds.extend(range(int(low), int(high or low) + 1))
    return seeds


def render_conf(template, overrides, raw_dir):
    """Replace or append the keys of the template; everything else stays as written."""
    for key in overrides:
        if key in OUTPUT_KEYS:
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
    def __init__(self, args, spec, case, seed, runs_root, repos, simulator):
        self.spec, self.case, self.seed = spec, case, seed
        self.run_id = f"{case['name']}_s{seed}" + (f"_{args.tag}" if args.tag else "")
        self.dir = runs_root / spec["id"] / self.run_id
        self.raw = self.dir / "raw"
        self.simulator = simulator
        self.repos = repos
        self.args = args
        # Everything that can be wrong with the inputs fails here, before any directory is touched.
        conf = {**spec.get("conf", {}), **case.get("conf", {})}
        template = resolve_input(spec.get("conf_template", ""), "conf_template")
        self.conf_text = render_conf(template, conf, self.raw)
        if "ENABLE_MONITOR 1" in self.conf_text and "MON_END" not in self.conf_text:
            die("MON_END must be set when the monitors are enabled")
        self.conf_path = self.dir / "run.conf"
        self.topology = resolve_input(case.get("topology", spec.get("topology", "")), "topology")
        self.workload = resolve_input(case.get("workload", spec.get("workload", "")), "workload")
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
        (self.raw / "flow.txt").write_text("0\n")
        (self.raw / "trace.txt").write_text("0\n")
        self.conf_path.write_text(self.conf_text)
        spec = self.spec
        self.command = [str(self.simulator), "-t", str(self.threads), "-w", str(self.workload),
                        "-n", str(self.topology), "-c", str(self.conf_path)]
        self.manifest = {
            "exp_id": spec["id"], "run_id": self.run_id, "case": self.case["name"], "seed": self.seed,
            "seed_effective": False, "tag": self.args.tag, "status": "running",
            "started": datetime.datetime.now().isoformat(timespec="seconds"), "host": socket.gethostname(),
            "command": self.command, "env": self.env, "cwd": str(self.raw), "timeout_s": self.timeout,
            "allow_dirty": self.args.allow_dirty, "repos": self.repos,
            "simulator_sha256": sha256(self.simulator), "topology_sha256": sha256(self.topology),
            "workload_sha256": sha256(self.workload), "spec": spec, "case_settings": self.case,
        }
        write_json(self.dir / "manifest.json", self.manifest)

    def execute(self, stop):
        start = time.time()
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
    ap.add_argument("--seeds", help="for example 1-10 or 1,3,5; default: spec seeds, else 1")
    ap.add_argument("--tag", help="suffix for the run directories; keeps older runs untouched")
    ap.add_argument("--force", action="store_true", help="rename existing run directories to <run-id>.old-<time>, then run")
    ap.add_argument("--allow-dirty", action="store_true", help="allow uncommitted changes or a stale simulator (debugging only)")
    ap.add_argument("--jobs", type=int, default=1, help="number of simulations running at the same time")
    ap.add_argument("--dry-run", action="store_true", help="print the planned runs and exit")
    ap.add_argument("--runs-root", default=str(ROOT / "SimAI-runs"), help=argparse.SUPPRESS)
    ap.add_argument("--simulator", default=str(SIMULATOR), help=argparse.SUPPRESS)
    ap.add_argument("--spec", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.tag and not args.tag.replace("-", "").replace("_", "").isalnum():
        die("--tag may only contain letters, digits, - and _")

    spec_path = Path(args.spec) if args.spec else EXP_DIR / "experiments" / args.exp_id / "spec.yaml"
    if not spec_path.is_file():
        die(f"no such experiment: {spec_path}")
    spec = yaml.safe_load(spec_path.read_text())
    if spec.get("id") != args.exp_id:
        die(f"id in spec.yaml ({spec.get('id')}) differs from the directory name ({args.exp_id})")
    cases = spec.get("cases") or die("spec.yaml has no cases")
    names = [c["name"] for c in cases]
    if len(names) != len(set(names)):
        die("case names must be unique")
    if args.only:
        wanted = args.only.split(",")
        for name in wanted:
            if name not in names:
                die(f"no such case: {name}; available: {', '.join(names)}")
        cases = [c for c in cases if c["name"] in wanted]
    seeds = parse_seeds(args.seeds or spec.get("seeds", 1))

    simulator = Path(args.simulator)
    runs_root = Path(args.runs_root)
    if not simulator.is_file():
        die(f"simulator not found: {simulator}; build it with SimAI/scripts/build.sh -c ns3")
    repos = {name: repo_state(path) for name, path in REPOS.items()}
    runs = [Run(args, spec, case, seed, runs_root, repos, simulator) for case in cases for seed in seeds]

    existing = [r for r in runs if r.dir.exists()]
    if args.dry_run:
        for r in runs:
            print(("exists  " if r.dir.exists() else "new     ") + str(r.dir))
        return
    if existing and not args.force:
        die("these runs already exist, nothing was run or changed:\n  "
            + "\n  ".join(str(r.dir) for r in existing)
            + "\nuse --tag <name> to keep them and run again, or --force to rename them to <run-id>.old-<time>")
    dirty = [name for name, state in repos.items() if state["dirty"]]
    stale = stale_sources(simulator)
    if not args.allow_dirty:
        if dirty:
            die(f"uncommitted changes in: {', '.join(dirty)}; commit them, or use --allow-dirty for a debugging run")
        if stale:
            die("simulator is older than these sources, rebuild it first:\n  " + "\n  ".join(stale))
    if shutil.disk_usage(runs_root.parent).free < MIN_FREE_BYTES:
        die(f"less than {MIN_FREE_BYTES // 1024 ** 3} GB free; a full disk would silently truncate the output files")

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    for r in existing:
        target = r.dir.with_name(f"{r.run_id}.old-{stamp}")
        if target.exists():
            die(f"{target} already exists")
        r.dir.rename(target)
        print(f"kept old data: {target}")
    for r in runs:
        r.prepare()

    if len(seeds) > 1:
        print("note: SEED is not implemented yet; seeds only label repetitions, and repeats of one configuration "
              "may produce identical results, so they are not independent samples (manifest: seed_effective=false)")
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
