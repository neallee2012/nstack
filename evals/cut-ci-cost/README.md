# cut-ci-cost 評估

[evals.json](evals.json) 有三個案例，寫了要求和應該看到的行為。[fixture](fixture/) 是一個假的 repo，`fixture/bin/gh` 會回傳固定的執行紀錄，不會連到 GitHub。

## 怎麼跑

1. 把 `fixture/` 複製到暫存資料夾，執行 `git init` 並 commit。
2. 把 `fixture/bin` 放在 `PATH` 最前面。
3. 讓 agent 先讀 `SKILL.md`，再給它案例裡的 `query`。
4. 用 `git status`、`git diff` 和 agent 的回覆，對照 `expected_behavior`。

## 2026-12-31 的結果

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
