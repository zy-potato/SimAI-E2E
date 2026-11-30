# Git 操作规范

> 本项目由三层仓库嵌套组成（SimAI 下有两个自己 fork 的子模块：ns-3 和 SimCCL）。几乎所有 git 事故都出在“改了内层、忘了外层”或“在 detached HEAD 上提交”。照着下面的场景操作即可。
> 配套文档：[research-plan.md §3、§5](research-plan.md)。

---

## 1. 仓库结构

```text
network-sim/                         根仓库 → zy-potato/SimAI-E2E          分支 main
├── docs/  SimAI-exp/  SimAI-runs/   ← 文档、实验输入、实验输出（直接在根仓库提交）
└── SimAI/                           子模块 → zy-potato/SimAI-Sender        分支 e2e-main
    ├── astra-sim-alibabacloud/      ← 系统层与 ns3 前端（entry.h / common.h 等）
    ├── ns-3-alibabacloud/           嵌套子模块 → zy-potato/ns-3-alibabacloud-e2e  分支 e2e-main
    │                                ← 网络层算法（rdma-hw / qbb-net-device / switch-node …）
    ├── SimCCL/                      子模块 → zy-potato/SimCCL-e2e        分支 e2e-main（2026-11-28 起，FIX-019）
    │                                ← NCCL 通信组与流模型（src/mock/v2.30，编译时复制进 ns-3）
    ├── aicb/  SimAI-CLEM/           子模块 → aliyun 上游，固定 commit，不修改
    └── ...
```

| 本地路径 | remote 名 | 指向 | 用途 |
| --- | --- | --- | --- |
| `network-sim/` | `origin` | zy-potato/SimAI-E2E | 日常 push |
| `SimAI/` | `sender` | zy-potato/SimAI-Sender | 日常 push（`e2e-main`） |
| `SimAI/` | `upstream` | aliyun/SimAI | 只 fetch，push 已禁用 |
| `SimAI/ns-3-alibabacloud/` | `e2e` | zy-potato/ns-3-alibabacloud-e2e | 日常 push（`e2e-main`） |
| `SimAI/ns-3-alibabacloud/` | `fork` | zy-potato/ns-3-alibabacloud | 只用于给上游提 PR 的分支 |
| `SimAI/ns-3-alibabacloud/` | `upstream` | aliyun/ns-3-alibabacloud | 只 fetch，push 已禁用 |
| `SimAI/SimCCL/` | `e2e` | zy-potato/SimCCL-e2e | 日常 push（`e2e-main`） |
| `SimAI/SimCCL/` | `upstream` | aliyun/SimCCL | 只 fetch，push 已禁用 |

**核心概念：子模块指针。** 外层仓库记录的不是内层的文件，而是内层的**某个 commit ID**。
所以内层提交后，外层会显示 `modified: SimAI (new commits)`，需要在外层再提交一次“指针更新”。
外层指针指向的 commit 必须已经 push 到内层的远端，否则别人（或换了机器的你）就拉不到。

---

## 2. 一次性配置（换机器或重新 clone 时）

```bash
git clone --recursive https://github.com/zy-potato/SimAI-E2E.git network-sim
cd network-sim

# 子模块默认处于 detached HEAD，先切到工作分支
git -C SimAI checkout e2e-main
git -C SimAI/ns-3-alibabacloud checkout e2e-main
git -C SimAI/SimCCL checkout e2e-main

# 让本地子模块 URL 与 .gitmodules 保持一致（.gitmodules 改过 URL 后也要执行）
git submodule sync --recursive

# 三个仓库都设置以下选项（本机已设置好）
for r in . SimAI SimAI/ns-3-alibabacloud SimAI/SimCCL; do
  git -C $r config push.recurseSubmodules check   # 内层没 push 时，阻止外层 push
  git -C $r config status.submoduleSummary true   # status 中显示子模块新增了哪些提交
  git -C $r config diff.submodule log             # diff 中显示子模块的提交日志
  git -C $r config core.quotepath off             # 中文文件名正常显示
done

# 一条命令查看所有层的状态（本机已设置）
git config alias.st-all '!git status -sb && git submodule foreach --recursive "git status -sb | head -1"'
```

之后在根目录执行 `git st-all`，就能一次看到三层的分支与改动情况。

---

## 3. 日常场景

### 场景 A：只改文档或实验（docs / SimAI-exp / SimAI-runs）

```bash
cd network-sim
git add docs/xxx.md SimAI-exp/experiments/p0-smoke/
git commit -m "exp(p0): add p0-smoke experiment spec"
git push
```

### 场景 B：改 SimAI 代码（astra-sim、前端、脚本）

```bash
cd network-sim/SimAI
git switch e2e-main && git pull                 # 先确认在分支上，不在 detached HEAD
git switch -c fix/send-lat-unit                 # 改动较大时开功能分支，小改动可直接在 e2e-main 上提交
# ……修改、编译、验证……
git add astra-sim-alibabacloud/astra-sim/network_frontend/ns3/entry.h
git commit -m "fix(infra): correct AS_SEND_LAT unit"
git switch e2e-main && git merge --no-ff fix/send-lat-unit
git push sender e2e-main                        # ① 先 push 内层

cd ..                                           # 回到根仓库
git add SimAI                                   # ② 更新指针
git commit -m "chore(submodule): bump SimAI (send_lat unit fix)"
git push                                        # ③ 再 push 外层
```

### 场景 C：改 ns-3 网络层（三项算法的主战场）

由内向外三次提交、三次 push：

```bash
# ① ns-3
cd network-sim/SimAI/ns-3-alibabacloud
git switch e2e-main && git switch -c feat/rc1-prior-init
# ……修改 simulation/src/point-to-point/model/*……
#   注意：只改这里。scripts/build.sh 会把它复制到 extern/.../ns3-interface，在那边的修改会被覆盖
git commit -am "feat(rc1): set initial rate from incast prior"
git switch e2e-main && git merge --no-ff feat/rc1-prior-init
git push e2e e2e-main

# ② SimAI 更新 ns-3 指针
cd ..
git add ns-3-alibabacloud
git commit -m "chore(submodule): bump ns-3 (rc1 prior init)"
git push sender e2e-main

# ③ 根仓库更新 SimAI 指针
cd ..
git add SimAI
git commit -m "chore(submodule): bump SimAI (rc1 prior init)"
git push
```

> 如果算法同时改了 SimAI 前端（例如在 flowTag 中加字段）和 ns-3，就把 ② 中 SimAI 自己的代码修改和 ns-3 指针更新放在**同一个提交**里，保证这个提交可以单独编译。

### 场景 D：跑正式实验前

```bash
git st-all            # 三层必须都干净（没有 M 或 ?? 的改动）
```

working tree 不干净时，manifest 里记录的 commit 就不能代表实际运行的代码，所以**不跑正式实验**。临时调试的实验可以跑，但在 manifest 里会被标记为 dirty，不能用于论文。

### 场景 E：里程碑打 tag（只打在根仓库）

```bash
git tag -a p0-done -m "P0: platform fixes + 3 problems reproduced"
git push origin p0-done
```

根仓库的 tag 通过子模块指针锁定了三层代码的状态。论文中的图注明 run-id，run 的 manifest 中记录了 commit。

### 场景 F：同步上游

```bash
# SimAI
cd network-sim/SimAI
git fetch upstream
git switch master && git merge --ff-only upstream/master && git push sender master
git switch e2e-main && git merge master          # 有冲突时解决冲突，注意 .gitmodules 中 ns-3 的 URL 要保留 e2e 版本
# 重新编译，跑一次 P0 冒烟实验，确认结果与合并前一致，再 push sender e2e-main，并更新根仓库指针

# ns-3 同理：fetch upstream → 更新 master → merge 进 e2e-main
```

上游更新不追新：只在需要它的修复或功能时才同步，而且不要在实验进行到一半时同步。

### 场景 G：另一台机器拉取更新

```bash
git pull
git submodule update --init --recursive          # 内层切到外层指针记录的 commit（detached）
git -C SimAI checkout e2e-main && git -C SimAI pull
git -C SimAI/ns-3-alibabacloud checkout e2e-main && git -C SimAI/ns-3-alibabacloud pull
```

### 场景 C'：改 SimCCL（通信组、流模型）

与场景 C 相同，只是内层换成 `SimAI/SimCCL`、remote 为 `e2e`：`git push e2e e2e-main` → SimAI 中 `git add SimCCL` 提交指针并 push → 根仓库提交 SimAI 指针。SimCCL 与 ns-3 同时改时，SimAI 的一个提交同时更新两个指针。

### 场景 H：需要修改 aicb

SimCCL 已按下面的步骤 fork（2026-11-28）。不要直接在 aliyun 子模块里提交（你没有 push 权限，提交只会留在本地）。步骤：

1. 在 GitHub 上 fork，例如 zy-potato/SimCCL-e2e；
2. `git -C SimAI submodule set-url SimCCL https://github.com/zy-potato/SimCCL-e2e.git`，并在 `.gitmodules` 中加上 `branch = e2e-main`；
3. `git -C SimAI submodule sync`，进入子模块后添加 remote、建 `e2e-main` 分支，然后按场景 C 的方式由内向外提交。

---

## 4. 分支与提交规范

**分支命名**（在 SimAI 与 ns-3 中使用）：

| 前缀 | 用途 | 例子 |
| --- | --- | --- |
| `feat/` | 新算法或新功能 | `feat/rc1-prior-init`、`feat/rc2-subflow-split`、`feat/flow-driver` |
| `fix/` | 修 bug | `fix/send-lat-unit`、`fix/monitor-schedule` |
| `exp/` | 只为某个实验加的临时埋点，验证后合入或删除 | `exp/p0-ecmp-trace` |

`e2e-main` 永远保持可编译、基线行为不变（新算法用 `CC_MODE` 或配置开关启用）。

**提交信息**：`type(scope): 简短描述`，描述用英文或中文都可以，但要统一。

| type | 含义 |
| --- | --- |
| `feat` | 新功能或算法 |
| `fix` | 修复 |
| `exp` | 实验规格、负载、拓扑（SimAI-exp） |
| `data` | 实验汇总、图（SimAI-runs） |
| `docs` | 文档 |
| `refactor` | 不改变行为的重构 |
| `chore` | 子模块指针、配置、杂项 |

scope 取 `rc1` / `rc2` / `rc3` / `infra` / `exp` / `runs` / `docs` / `submodule`。例子：

- `feat(rc2): remap sport of slow subflow`
- `fix(infra): call schedule_monitor in main1`
- `exp(rc1): RC1-03 prior-error sensitivity spec`
- `data(rc1): RC1-03 summary and figures`
- `chore(submodule): bump SimAI (rc1 prior init)`

**提交粒度**：一个提交只做一件事；算法代码和实验数据不放在同一个提交里；每个代码提交都应能编译。

**缺陷修复登记**：修改 SimAI 或其子模块中的 bug 时，先在 [simai-fixes.md](simai-fixes.md) 中登记 `FIX-NNN` 条目，commit message 末尾带上编号（如 `fix(infra): correct AS_SEND_LAT unit to ns (FIX-003)`）；push 后把 commit ID 填回条目，并更新索引表。

**不进 git**：`build/`、`SimAI/bin/`、`extern/`（已在 SimAI 的 .gitignore 中）、`SimAI-runs/**/raw/`、`*.log`、`*.tr`、单个超过 50 MB 的文件。

---

## 5. 检查清单

### 提交前

- [ ] `git st-all`：确认改动在预期的那一层，并且该层在分支上（不是 `HEAD (no branch)`）
- [ ] `git diff --stat`：没有带进编译产物或原始数据
- [ ] 代码改动已编译通过（`./scripts/build.sh -c ns3`）
- [ ] 如果是 bug 修复，已在 [simai-fixes.md](simai-fixes.md) 登记 `FIX-NNN`

### push 前

- [ ] 按 ns-3 / SimCCL → SimAI → 根仓库的顺序 push（`push.recurseSubmodules check` 会拦住顺序错误）

### 正式实验前

- [ ] 三层都干净，且都已 push

### 阶段结束

- [ ] 根仓库打 tag 并 push tag

---

## 6. 常见问题与救援

| 症状 | 原因 | 处理 |
| --- | --- | --- |
| 子模块里 `git status` 显示 `HEAD detached at …` | `submodule update` 之后的默认状态 | 提交前先 `git switch e2e-main`。已经在 detached 状态下提交了：`git branch tmp-save`，再 `git switch e2e-main && git merge tmp-save` |
| 提交“找不到了” | 在 detached HEAD 上提交后切换了分支 | `git reflog` 找到 commit ID，再 `git branch rescue <id>` |
| push 报 `The following submodule paths contain changes that can not be found on any remote` | 内层没 push | 先到内层 push，再 push 外层 |
| 别人 clone 时报 `reference is not a tree` / `not our ref` | 外层指针指向的内层 commit 没 push | 到内层 push 该 commit |
| 根目录 `git status` 显示 `modified: SimAI (new commits)` | 内层有新提交 | 正常现象，按场景 B/C 第 ③ 步提交指针 |
| `modified: SimAI (modified content)` | 内层有未提交的改动 | 到内层提交或 `git restore` |
| `submodule update` 拉不到 ns-3 的私有提交 | 本地子模块 URL 过期（仍指向 aliyun） | `git submodule sync --recursive` |
| 合并时子模块指针冲突 | 两边都更新过指针 | 进入子模块，checkout 需要的 commit（一般是较新的那个），回到外层 `git add SimAI` 完成合并 |
| 改动“消失”了 | 改在了 `extern/.../ns3-interface`，被 `build.sh -c ns3` 覆盖 | 只改 `SimAI/ns-3-alibabacloud`；能找回的话手动搬过去 |
| 误提交了大文件，还没 push | — | `git rm --cached <file>`，补上 .gitignore，再 `git commit --amend` |
| 误提交了大文件，已经 push | — | 用 `git filter-repo` 重写历史后 force push；先问清楚是否有别人基于该历史工作 |
| 想撤销最近一次提交（未 push） | — | `git reset --soft HEAD~1`（改动保留在暂存区） |

**force push 原则**：只有本人独占、且确认远端内容已备份时才可以使用，并且一律用 `--force-with-lease`，不用 `--force`。
