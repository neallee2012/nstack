"""ci_cost.py 的測試，用 fixture/bin/gh 的固定資料，不會連到 GitHub。

python3 evals/cut-ci-cost/test_ci_cost.py
"""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / "skills/cut-ci-cost/scripts/ci_cost.py"
FAKE_GH = HERE / "fixture/bin/gh"

# 換掉腳本裡的 gh，Windows 上也能跑。每次呼叫在 CALLS 記一行
WRAPPER = """
import os, runpy, subprocess, sys, threading
lock = threading.Lock()
real, (script, fake) = subprocess.run, sys.argv[1:3]
def run(cmd, **kw):
    with lock, open(os.environ["CALLS"], "a") as f:
        f.write("x\\n")
    return real([sys.executable, fake, *cmd[1:]], **kw)
subprocess.run = run
sys.argv = [script, *sys.argv[3:]]
runpy.run_path(script, run_name="__main__")
"""


class CiCost(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def ci_cost(self, *args):
        # 關掉 UTF-8 模式並用 C 語系，重現不是 UTF-8 的系統
        env = {**os.environ, "XDG_CACHE_HOME": str(self.temp), "CALLS": str(self.temp / "calls"), "PYTHONUTF8": "0",
               "PYTHONCOERCECLOCALE": "0", "LC_ALL": "C"}
        env.pop("PYTHONIOENCODING", None)
        (self.temp / "calls").write_text("")
        done = subprocess.run([sys.executable, "-c", WRAPPER, str(SCRIPT), str(FAKE_GH), *args],
                              capture_output=True, encoding="utf-8", env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.calls = len((self.temp / "calls").read_text().split())
        return done.stdout

    def test_chinese_job_names_when_the_system_is_not_utf8(self):
        self.assertIn("後端測試", self.ci_cost("demo/web", "month", "ci.yml", "2026-11-01", "2026-11-02"))

    def test_shards_are_one_job(self):
        out = self.ci_cost("demo/web", "runs", "202611051")
        self.assertIn("全部 1 次：66 計費分鐘", out)          # 1+16+25+9+8+6+1
        self.assertNotIn("1/4", out)
        browser = next(line for line in out.splitlines() if line.endswith("  瀏覽器測試"))
        self.assertTrue(browser.startswith(" 72.7%"), browser)      # (25+9+8+6) ÷ 66
        self.assertIn("分成 4 片", out)
        self.assertIn("最慢的一片 1500 秒，最快 350 秒，平均 700 秒", out)

    def test_rerun_shard_is_counted_once(self):
        self.assertIn("分成 4 片", self.ci_cost("demo/web", "runs", "202612011"))        # 3/4 跑了三次

    def test_rerun_shard_uses_the_latest_attempt(self):
        # 前兩次 1 秒就失敗，不能拿來算輕重
        self.assertIn("最慢的一片 730 秒，最快 690 秒，平均 710 秒", self.ci_cost("demo/web", "runs", "202612011"))

    def test_summary_job_with_the_same_name_is_not_a_shard(self):
        out = self.ci_cost("demo/web", "runs", "202612021")
        self.assertIn("分成 4 片，上面的秒數是單片。最慢的一片 740 秒，最快 700 秒", out)

    def test_same_run_id_twice_is_counted_once(self):
        self.assertIn("全部 1 次：66 計費分鐘", self.ci_cost("demo/web", "runs", "202611051", "202611051"))

    def test_unwritable_cache_still_reports(self):
        (self.temp / "ci_cost").write_text("")                      # 該放資料夾的地方是一個檔案
        self.assertIn("全部 1 次：66 計費分鐘", self.ci_cost("demo/web", "runs", "202611051"))

    def test_versions_are_not_shards(self):
        source = SCRIPT.read_text(encoding="utf-8")
        scope = {"re": __import__("re")}
        exec(source[source.index("def group("):source.index("def when(")], scope)
        for name, want in {"test (2/6)": "test", "test (2)": "test", "test (2, 6)": "test", "後端（慢的 3/6）": "後端（慢的）",
                           "e2e (chromium, 1/4)": "e2e (chromium)",
                           "瀏覽器測試1/4": "瀏覽器測試", "test (1/4) / run": "test / run", "1/4": "1/4",
                           "test (3.12)": "test (3.12)", "test (ubuntu, 2)": "test (ubuntu, 2)", "build": "build"}.items():
            self.assertEqual(scope["group"](name), (want, want != name))

    def test_rerun_is_not_a_complete_run(self):
        out = self.ci_cost("demo/web", "runs", "202612011")
        self.assertIn("沒有完整的執行", out)
        self.assertIn("重跑過才全綠的 1 次不算完整", out)
        self.assertIn("[202612011]", out)

    def test_second_run_reads_finished_runs_from_disk(self):
        month = ("demo/api", "month", "ci.yml", "2026-11-29", "2026-11-30")
        first, calls = self.ci_cost(*month), self.calls
        second = self.ci_cost(*month)
        self.assertEqual(first, second)
        self.assertEqual((calls, self.calls), (7, 2))               # 2 天的清單，加上 5 次跑完的執行

    def test_broken_cache_file_is_fetched_again(self):
        first = self.ci_cost("demo/web", "runs", "202611051")
        cached, = self.temp.glob("ci_cost/*/*.json")
        cached.write_text('[{"name"')
        self.assertEqual(self.ci_cost("demo/web", "runs", "202611051"), first)


if __name__ == "__main__":
    unittest.main()
