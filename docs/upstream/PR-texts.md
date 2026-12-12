# PR titles and descriptions (for aliyun/SimAI maintainers)

Each PR is one patch in this directory, made against aliyun/SimAI `master` (a57d765). The three patches are
independent and apply in any order.

---

## U1 — `U1-send-lat-unit.patch`

**Title:** `fix(ns3): AS_SEND_LAT and the send_lat tables take effect in µs instead of ns`

**Description:**

### Problem

`SendFlow()` multiplies `send_lat` by 1000 and starts the RdmaClient with `Time(send_lat)`:

```cpp
send_lat *= 1000; // ns → ps (ns3 Time unit)
...
appCon.Start(Time(send_lat));
```

The comment assumes ps resolution, but the simulator's time resolution is 1 ns (`time.cc` sets `Time::NS`, nothing
changes it), and `Time(int64)` counts in that resolution. So every value in `send_lat_table_nvlink` /
`send_lat_table_net` (documented and written in ns, e.g. Ring/LL/NVLink = 7200) and every `AS_SEND_LAT=N` takes
effect as N **µs**. The multiplication was right in the first version, where `AS_SEND_LAT` was in µs; it was left in
when the 1.7 tables (in ns) were added.

### Effect (measured on this repository's own example)

`example/microAllReduce.txt` with `astra-sim-alibabacloud/inputs/config/SimAI.conf` (output paths made local), topology
from `gen_Topo_Template.py -topo Spectrum-X -g 16 -gt H100 -bw 400Gbps -nvbw 2400Gbps`, `-t 8`, current `master`
(a57d765) built with `scripts/build.sh -c ns3`:

| Setting | `master` | With this PR |
| --- | --- | --- |
| `AS_SEND_LAT` unset (tables) | 389,404 µs | 1,991.8 µs |
| `AS_SEND_LAT=3000` (meant as 3 µs) | 85,604 µs | 1,688.0 µs |

On `master`, every flow waits milliseconds before it starts, so the iteration time is inflated about 200x when the
variable is unset. The documented unit is ns, but `AS_SEND_LAT=3000` acts as 3 ms.

### Fix

- Remove the extra `* 1000`; start the client with `NanoSeconds(send_lat)` so the unit no longer depends on the global
  resolution.
- Reject a negative or non-integer `AS_SEND_LAT` with a message (it was silently accepted when negative).

Note for users: scripts that set `AS_SEND_LAT` in µs (e.g. `AS_SEND_LAT=6`) need the value in ns (`6000`), as the
README already documents.

---

## U2 — `U2-collective-fifo.patch`

**Title:** `fix(ns3): run each rank's collectives in issue order (FIFO), avoiding cross-rank deadlocks`

**Description:**

### Problem

The ns-3 frontend leaves `Sys::scheduling_policy` at its default, LIFO. When a rank issues a new collective while an
older one is still queued (e.g. the weight-gradient ReduceScatter / AllGather of consecutive layers), the newer one can
start first. Whether it does depends on local timing, so the ranks of one group can start different collectives, and
each then waits for peers that are working on another collective: the run never ends.

NCCL executes the collectives of a communicator in the order they are issued.

### Effect (measured)

A 2-layer Llama-style TP8 × DP16 training workload on a 128-GPU topology with ECMP between racks: instrumenting
`StreamBaseline::init()` showed that in one DP ring 14 ranks started streams 20 → 22 → 23 while 2 ranks started
20 → 19 → 22; stream 19 needs the whole ring, so the ranks waited on each other forever (the event queue drained with
the workload unfinished). On a single-path topology the order was also reshuffled, but identically on every rank, so
it did not hang. With FIFO the run completes (130,048 flows, the same set as on the single-path topology); results on
single-path topologies were unchanged in our tests.

### Fix

Set `scheduling_policy = SchedulingPolicy::FIFO` for every `Sys` created by the ns-3 frontend.

---

## U3 — `U3-mtp-races.patch`

**Title:** `fix(ns3): two data races under MTP (shared map insert in SendFlow, boostedTick on a deleted Sys)`

**Description:**

### Problems

1. `SendFlow()` ends with a debug log whose argument is
   `waiting_to_notify_receiver[std::make_pair(request->flowTag.tag_id, ...)]`, evaluated **outside** the
   `explicitCriticalSection` (the arguments are evaluated even when DEBUG logging is off). `operator[]` inserts a node
   into this global `std::map` whenever the key is missing (it is keyed by `tag_id`, while the bookkeeping uses
   `current_flow_id`, so it is usually missing), while other LP threads insert and erase in the same map under the
   lock. A concurrent `std::map` modification can corrupt the tree: a segfault or an endless loop.
2. `Sys::boostedTick()` reads `all_generators[0]` (or the first non-null entry) and then dereferences it. Another
   LP's thread can delete that `Sys` in between (a rank whose workload has finished sets its entry to null and frees
   it), so the pointer can dangle.

### Effect

Occasional crashes (signal 11) or hangs of multi-threaded runs (`-t 8`), not reproducible with the same seed because
they depend on thread timing; we saw two segfaults and one hang (no output for 20 minutes) among a few dozen runs of
small collective workloads. The results of runs that finish are not affected.

### Fix

1. Move the log into the critical section and print the counter just incremented (no `operator[]` on another key).
   The removed node was never read (`is_receive_finished()` looks up `current_flow_id`), so results are unchanged.
2. Remember the first network object as `Sys::clock_NI` when the systems are constructed (before the simulation
   starts; the network objects live until exit) and take the time from it. Every network's `sim_get_time()` returns
   `Simulator::Now()`, so the value is the same as before.

Verification: byte-identical outputs (sorted `fct.txt`, monitors) before and after for DCQCN / TIMELY / HPCC with 1
and 8 threads; no crash or hang in the following full regression.
