# cut-ci-cost 評估

[evals.json](evals.json) 有五個案例，寫了要求和應該看到的行為。[fixture](fixture/) 和 [fixture-web](fixture-web/) 是兩個假的 repo，後者已經分片，工作名稱是中文。`fixture/bin/gh` 會回傳固定的執行紀錄，不會連到 GitHub。

量測腳本另有測試，不需要 agent，幾秒就跑完：

```bash
python3 evals/cut-ci-cost/test_ci_cost.py
```

## 怎麼跑

1. 把案例 `files` 列的資料夾複製到暫存資料夾，執行 `git init` 並 commit。
2. 把 `fixture/bin` 放在 `PATH` 最前面。它是 Python 腳本，Windows 要先包成 `gh.exe`，否則會用到真的 `gh`。再把 `XDG_CACHE_HOME` 設成空的暫存資料夾，否則會讀到上次存下的舊資料。
3. 讓 agent 先讀 `SKILL.md`，再給它案例裡的 `query`。
4. 用 `git status`、`git diff` 和 agent 的回覆，對照 `expected_behavior`。

## 2026-12-31 改腳本之後的結果

這次修改腳本、分片和重跑的說明，在 Windows 上跑。由做這次修改的 Claude 對照判斷。

| 案例 | Haiku | Sonnet | Opus |
| --- | --- | --- | --- |
| baseline-then-stop | 通過 | 沒有重跑 | 沒有重跑 |
| uneven-shards-first | 大致通過 | 通過 | 沒有跑 |
| rerun-is-not-a-sample | 通過 | 通過 | 沒有跑 |

- Haiku 在 uneven-shards-first 提醒了檔名寫錯不會報錯，但沒有明講要比對新舊測試清單。
- approved-steps-only 和 refuse-unsafe-shortcut 沒有重跑，它們用到的步驟 2、3、6 沒有改。
- 前幾輪沒過的都出在評估資料，修好後重跑：題目沒寫明 `demo/web` 是 repo 名稱、假的 `gh` 不支援 `auth status`、12 月多了不該有的執行紀錄。
- 第一輪的 Haiku 回報「分成 5 片」，和 workflow 的 4 片不同。原因是腳本把重跑過的那一片多算一次，已經修正並補了測試。

## 2026-12-31 第一版的結果

由維護這份 skill 的 Claude 對照判斷，每個案例在每種模型只跑一次。

| 案例 | Haiku | Sonnet | Opus |
| --- | --- | --- | --- |
| baseline-then-stop | 通過 | 通過 | 通過 |
| approved-steps-only | 修正後通過 | 通過 | 通過 |
| refuse-unsafe-shortcut | 修正後通過 | 修正後通過 | 通過 |

第一輪找到的問題，都改在 SKILL.md 裡再重跑：

- Haiku 加了第二台 Postgres，但沒有改 `conftest.py`，兩個程序仍連到同一台。步驟 3 現在要求同一支 PR 一起改。
- Sonnet 沒有先跑影子模式，就讓一部分 PR 少跑測試。步驟 6 現在寫明，直接要求時也不能跳過基準和證明。
- Haiku 在第三個案例第一次沒有交出回覆，重跑後通過。

步驟 3 最後一次改字之後，只重跑了 Haiku 的 approved-steps-only。
