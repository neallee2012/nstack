"""CI 等待時間、排隊、計費分鐘、牌價。需要已登入的 gh。
ci_cost.py OWNER/REPO runs ID [ID...]                        指定的執行（修改後用）
ci_cost.py OWNER/REPO month WORKFLOW.yml 起日 迄日 [事件]     一段期間（基準用，UTC，含迄日）
日期寫成 YYYY-MM-DD。加上事件名稱（例如 pull_request）就只算那種觸發方式。
--skip-ok 工作名稱：這個工作被略過時，仍算完整執行。放在指令最後，可以重複，* 代表任意文字
跑完的執行會存在 ~/.cache/ci_cost（有設 XDG_CACHE_HOME 就放那裡），再量一次不用重抓。要重抓就刪掉那個資料夾
"""
import argparse, json, math, os, re, subprocess, sys, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

# 牌價（美元／分鐘），用之前先核對 docs.github.com/en/billing/reference/actions-runner-pricing
RATE = {"ubuntu-slim": .002, "ubuntu-latest": .006, "ubuntu-24.04": .006, "ubuntu-22.04": .006,
        "ubuntu-24.04-arm": .005, "windows-latest": .010, "windows-2025": .010, "windows-2022": .010,
        "macos-latest": .062, "macos-15": .062, "macos-26": .062}

for stream in (sys.stdout, sys.stderr):              # Windows 預設不是 UTF-8，印中文會當掉
    stream.reconfigure(encoding="utf-8")

def day(s):
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{s} 不是有效的日期，請寫成 YYYY-MM-DD")

cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
cli.add_argument("repo")
modes = cli.add_subparsers(dest="mode", required=True)
by_id, by_month = modes.add_parser("runs"), modes.add_parser("month")
by_id.add_argument("ids", nargs="+", type=int)
by_month.add_argument("workflow")
by_month.add_argument("since", type=day)
by_month.add_argument("until", type=day)
by_month.add_argument("event", nargs="?")
for mode in (by_id, by_month):
    mode.add_argument("--skip-ok", action="append", default=[])
args = cli.parse_args()

def gh(path):
    for wait in (2, 8, None):                        # 暫時失敗時再試兩次，被限流就等久一點
        try:
            done = subprocess.run(["gh", "api", f"repos/{args.repo}/{path}"], capture_output=True, encoding="utf-8")
        except FileNotFoundError:
            sys.exit("找不到 gh，請先安裝並登入：https://cli.github.com/")
        if done.returncode == 0:
            return json.loads(done.stdout)
        limited = re.search(r"rate limit|HTTP 429", done.stderr)
        if wait is None or not limited and re.search(r"HTTP 4\d\d", done.stderr):
            sys.exit(f"GitHub API 失敗，沒有算出結果：{path}\n{done.stderr.strip()}")
        time.sleep(60 if limited else wait)

def pages(path, key):
    page, out = 1, []
    while True:
        got = gh(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        if key == "workflow_runs" and got["total_count"] > 1000:
            sys.exit(f"{path} 超過 1,000 筆，GitHub 不會全部回傳，請改用事件名稱縮小範圍")
        out += got[key]
        if page * 100 >= got["total_count"]:
            return out
        page += 1

KEEP = ("name", "conclusion", "labels", "run_attempt", "runner_id", "runner_name", "created_at", "started_at", "completed_at")

def jobs_of(run):
    """一次執行的所有工作。跑完就不會再變，所以存在本機；重跑會換一個 run_attempt，不會讀到舊的"""
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ci_cost"
    file = base / args.repo.replace("/", "__") / f"{run['id']}-{run['run_attempt']}.json"
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):                    # 沒有存過，或檔案壞了
        pass
    jobs = [{k: j[k] for k in KEEP} for j in pages(f"actions/runs/{run['id']}/jobs?filter=all", "jobs")]
    if run["status"] == "completed":
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            part = file.with_suffix(f".{os.getpid()}")
            part.write_text(json.dumps(jobs), encoding="utf-8")
            part.replace(file)                       # 寫完才換上去，中斷時不會留下半個檔
        except OSError:                              # 存不了只是下次要重抓，照樣算出結果
            pass
    return jobs

def group(name):
    """（合併後的名稱, 是不是分片）：「test (2/6)」「test (2)」「test (2, 6)」都算 test 的分片，「test (3.12)」不動。
    彙總工作常和分片同名，所以要分開。只有整數的版本（例如 Node 的「test (20)」）分不出來，也會合併"""
    short = re.sub(r"\s*,?\s*(?<![\d./])\d+\s*/\s*\d+(?![\d./])", "", name)
    short = re.sub(r"\s*[（(]\s*[)）]|\s*[（(]\s*\d+(\s*,\s*\d+)*\s*[)）]$", "", short) or name
    return short, short != name

def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def measure(run):
    jobs = jobs_of(run)
    # 只重跑失敗的工作時，沒重跑的會被複製到新的一次嘗試，但不會再收費，所以只留最早那筆
    jobs = list({(j["name"], j["runner_id"], j["started_at"]): j
                 for j in sorted(jobs, key=lambda j: -j["run_attempt"])}.values())
    ran = [j for j in jobs if j["conclusion"] != "skipped" and j["runner_name"] and j["completed_at"]]
    skipped = {j["name"] for j in jobs if j["conclusion"] == "skipped"}
    blocking = {n for n in skipped if not any(re.fullmatch(re.escape(ok).replace(r"\*", ".*"), n) for ok in args.skip_ok)}
    rows = []
    for j in ran:
        price = next((RATE[l] for l in j["labels"] if l in RATE), None)
        if price is None:
            sys.exit(f"RATE 沒有 {j['labels']} 的單價，請查官方單價補上；自架機器填自己的成本")
        sec = (when(j["completed_at"]) - when(j["started_at"])).total_seconds()
        mins = max(1, math.ceil(sec / 60))          # 每個工作各自進位到整分鐘
        queue = (when(j["started_at"]) - when(j["created_at"])).total_seconds()
        rows.append((j["name"], sec, mins, mins * price, queue))
    end = max((when(j["completed_at"]) for j in ran), default=None)
    green = run["conclusion"] == "success" and run["run_attempt"] == 1
    return dict(
        id=run["id"], rows=rows, mins=sum(r[2] for r in rows), usd=sum(r[3] for r in rows),
        wait=(end - when(run["run_started_at"])).total_seconds() / 60 if end else 0,
        # 等待時間只看「一次跑完、全綠、只略過 --skip-ok 列出的工作」的執行，才是同樣的工作量
        full=green and not blocking and all(j in ran or j["conclusion"] == "skipped" for j in jobs),
        green=green, skipped=skipped, blocking=blocking,
        rerun=run["conclusion"] == "success" and run["run_attempt"] > 1)

if args.mode == "runs":
    runs = [gh(f"actions/runs/{i}") for i in args.ids]
else:
    if args.since > args.until:
        cli.error(f"起日 {args.since} 比迄日 {args.until} 晚")
    event = f"&event={args.event}" if args.event else ""
    days = [args.since + timedelta(d) for d in range((args.until - args.since).days + 1)]
    runs = [r for d in days                          # 逐日查，避開單次查詢 1,000 筆上限
            for r in pages(f"actions/workflows/{args.workflow}/runs?created={d}{event}", "workflow_runs")]
runs = list({r["id"]: r for r in runs}.values())     # 同一次執行只算一次
if not runs:
    sys.exit("這段期間沒有任何執行，請檢查日期、workflow 檔名和事件名稱")
if unfinished := [r["id"] for r in runs if r["status"] != "completed"]:
    print(f"排除還沒跑完的 {len(unfinished)} 次：{unfinished}")
    runs = [r for r in runs if r["status"] == "completed"]
    if not runs:
        sys.exit("沒有已經跑完的執行，沒有數字可以算")
if not runs[0]["repository"]["private"]:
    print("這是 public repo，標準機器不收費。下面的美元只是用牌價換算，請看等待時間")
with ThreadPoolExecutor(16) as pool:
    data = list(pool.map(measure, runs))

total = sum(d["mins"] for d in data)
print(f"全部 {len(data)} 次：{total:,} 計費分鐘，US${sum(d['usd'] for d in data):.2f}")
full = [d for d in data if d["full"]]
if full:
    wait = sorted(d["wait"] for d in full)
    p95 = f"，p95 {wait[math.ceil(len(wait) * .95) - 1]:.1f}" if len(wait) >= 20 else ""    # 太少時沒有意義
    print(f"完整 {len(full)} 次：等待中位數 {median(wait):.1f} 分（{wait[0]:.1f} 到 {wait[-1]:.1f}{p95}），"
          f"計費中位數 {median(d['mins'] for d in full):.0f} 分，US${median(d['usd'] for d in full):.3f}，"
          f"執行時間相加的中位數 {median(sum(r[1] for r in d['rows']) for d in full) / 60:.0f} 分")
else:
    print("沒有完整的執行，算不出等待中位數")
if reruns := [d["id"] for d in data if d["rerun"]]:
    print(f"重跑過才全綠的 {len(reruns)} 次不算完整。要量等待時間，請觸發新的執行：{reruns}")
if blocked := Counter(n for d in data if d["green"] for n in d["blocking"]):
    print("下面的工作被略過，所以那幾次全綠的執行不算完整。不是測試、而且本來就會略過的，用 --skip-ok 加進來：")
    for name, n in blocked.most_common():
        print(f"  {n:4d} 次  {name}")
if allowed := Counter(n for d in full for n in d["skipped"]):
    print("略過但仍算完整的工作（--skip-ok）：" + "、".join(f"{name} {n} 次" for name, n in allowed.most_common()))
jobs = defaultdict(list)                             # 工作名稱（分片合併）→ 每次執行裡的那幾片
for d in data:
    parts = defaultdict(list)
    for row in d["rows"]:
        parts[group(row[0])].append(row)
    for name, rows in parts.items():
        jobs[name].append(rows)
for (name, _), by_run in sorted(jobs.items(), key=lambda kv: -sum(r[2] for rows in kv[1] for r in rows)):
    rows = [r for one in by_run for r in one]
    print(f"{sum(r[2] for r in rows) / total:6.1%}  執行 {median(r[1] for r in rows):5.0f} 秒  "
          f"排隊 {median(r[4] for r in rows):4.0f} 秒  {len(by_run):4d} 次  {name}")
    # 每片只算一次。measure 把新的嘗試排在前面，倒著放，重跑過的就留下最後一次
    if split := [list(x.values()) for one in by_run if len(x := {r[0]: r[1] for r in reversed(one)}) > 1]:
        print(f"        分成 {median(map(len, split)):.0f} 片，上面的秒數是單片。最慢的一片 {median(map(max, split)):.0f} 秒，"
              f"最快 {median(map(min, split)):.0f} 秒，平均 {median(sum(x) / len(x) for x in split):.0f} 秒")
