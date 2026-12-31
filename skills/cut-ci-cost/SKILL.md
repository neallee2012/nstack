---
name: cut-ci-cost
description: 降低 GitHub Actions 的 CI 等待時間和費用，並保留必要檢查。CI 太慢、太貴、費用突然變高、測試要拆片或平行跑、想只跑受影響的測試時使用。Use to audit or speed up CI, cut Actions cost, or add test selection.
license: MIT
---

# 降低 CI 成本與等待時間

同時降低等待時間和計費分鐘，並保留必要檢查。先量基準、取得同意，再依步驟的順序修改。每一步各開一支 PR，量完再做下一步。

步驟 1 到 5 每次都跑完整的測試。步驟 6 會減少每次執行的測試，使用者另外同意才做。

指令用 GitHub Actions 和 pytest 示範。其他平台或框架照同樣的順序，換成對應的功能和計費規則。

main 壞掉或 release 檢查失敗時，先修好再用這份 skill。

## 先確認範圍

1. 使用者要「評估」還是「修改」。評估只交出基準、最大的浪費和建議，不改檔案。
2. 要處理的 repo、workflow、觸發事件和機器種類，以及怎樣算成功。
3. PR、main、排程、平台、安全和 release 的必要檢查，以及每一項在防什麼問題。

## 全程都要遵守

- **必要檢查**的名稱與內容不變。不改 ruleset，非改不可時停下來請使用者決定。
- **測試數量**不變。修改前後都記「執行幾個、略過幾個」，變少就停下來查。步驟 6 是唯一的例外。
- **斷言**不放寬。不加重試、skip 或 `continue-on-error`。
- **main、release 和部署**照原本跑完整的檢查，不取消、不挑測試，步驟 6B 同意移走的除外。先查哪些流程會讀 main 的 CI 結果，它們依賴的執行紀錄不能動。
- **不確定就照跑。** 判斷出錯或資料不足時，跑更大的範圍或直接失敗，不可以略過。
- **每個新的保護都要故意弄壞一次**，確認會變紅。弄壞的 commit 放在用完就丟的分支，不合併。CI 只由 PR 觸發時，為它開一支草稿 PR，用完關掉。
- 會動到上版關卡、套件來源規定或架構的方法，只列出省多少和風險，交給負責人決定。
- 改 repo 設定、修產品程式、開 issue、合併 PR，都要另外取得同意。

## 1. 量基準

先讀 workflow、branch ruleset 和 repo 對 CI 的規定，再用文末的腳本量最近 30 天，日期寫成 YYYY-MM-DD：

```bash
python3 ci_cost.py OWNER/REPO month ci.yml 起日 迄日                # 整月費用
python3 ci_cost.py OWNER/REPO month ci.yml 起日 迄日 pull_request   # PR 的等待時間
```

1. 核對腳本裡的[單價](https://docs.github.com/en/billing/reference/actions-runner-pricing)。public repo 用標準機器[不收費](https://docs.github.com/en/billing/concepts/product-billing/github-actions)，只需要看等待時間；大型機器仍會收費。兩種 repo 的[機器規格](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)也不同。
2. 看計費分鐘的佔比，從最大的工作開始。佔比 1% 的工作先不碰。
3. 找出決定等待時間的路徑，也就是最晚完成的工作和它等的工作。其他工作再快，等待時間也不會變。
4. 把等待拆成等前面的工作、排隊、準備環境、執行測試和彙總。排隊太久要處理的是機器數量，不是測試。
5. 費用突然變高時，比較前後一樣長的期間，依 repo、workflow、機器種類排出增加最多的項目，分開看次數、每次時間和單價。讀完失敗的紀錄，再判斷原因是產品、測試資料、資源不足、排隊，還是被新的 commit 取代。
6. 把結果給使用者看：目前的等待時間與費用、最花錢的三個工作、打算做哪幾步、每一步的效益、風險和證據。**停下來等同意，同意之前不改檔案、不開 PR。** 證據不足時，寫明缺什麼、怎麼補，不要硬改。

## 2. 拿掉重複的工作

這一步同時省時間和錢，先做。

### 不該啟動的執行

- **被取代的執行。** 同一個 PR 有新的 commit 時，用 [`concurrency`](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) 加 `cancel-in-progress` 取消舊的。群組用 `${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}`，讓每次 main 執行自成一組，不會被取消。
- **太晚才決定略過。** 用 job 的 `if`，在分到機器之前就判斷，不要等 checkout 和安裝完。
- **重複的自動審查。** AI 或外部審查每個 commit 最多一次，有實質修改再重審。repo 規定的審查要保留。改成本機審查時，模型用量要一起算。
- **沒人看的通知。** 只在失敗時才需要的回報工作，成功時不要啟動。
- **不必要的先後順序。** 建置或打包很少因為單元測試失敗而白跑時，兩個同時開始，都成功才放行。先查過去失敗幾次，算出白跑的費用。只限不發布、不推映像檔、不部署的工作。
- **背景工作越排越多。** 先比較排隊時間、每小時完成數、重試和實際產出，不要直接加機器。停止收新工作的時間，要早到足以做完已經領走的工作。
- **fork 和鏡像 repo。** 用不到 CI 就建議關掉 Actions。打開之前，先檢查繼承來的 `schedule`、`push`、macOS、Windows、大型矩陣、部署和 Dependabot 設定，估算最壞的每月費用，停用或縮小不需要的。

### 重複的準備工作

用 `pytest --durations=50 --durations-min=0.05` 分開看 setup、call、teardown，再對最慢的 setup 做 profile。

| 重複的工作 | 改法 |
| --- | --- |
| 每個測試重建 app，重新分析路由 | 重用分析結果，每個測試仍有自己的 app 和 override |
| 每個測試重連資料庫再清資料 | 整輪共用一條清理用的連線，測試本身的連線仍每次關掉 |
| 每個測試重新編譯 SQL | 共用 engine 的編譯快取 |
| 每個測試檔重跑整條 migration | 真的跑一次，其他用 `CREATE DATABASE ... TEMPLATE ...` 複製。複製時[來源資料庫不能有其他連線](https://www.postgresql.org/docs/current/manage-ag-templatedbs.html) |
| 每個測試都用 `TRUNCATE` 清小表 | 小表改用 `DELETE`，分界從 1 MB 開始試，量過再定。先確認外鍵順序、RLS、觸發器和序號重設，並檢查清完真的是空的 |
| 測試資料庫等資料寫進磁碟 | 用完就丟的測試資料庫可以關 `fsync`，量了有效才留。正式資料庫不能關 |
| 測試真的在等計時器 | 控制那個計時器，保留真正的清理路徑和失敗案例 |
| 每個檔案重開測試程序 | 重用執行環境，檔案之間重設 mock、計時器、連線、暫存資料和環境變數。單獨跑、一起跑、換順序跑都要過。依賴程序隔離的測試維持隔離 |

共用任何東西之前，先寫測試證明新舊兩條路徑的結果相同，而且狀態不會留給下一個測試。非同步連線不能跨 event loop 沿用。

### 重複的下載與安裝

分開量 checkout、還原快取、安裝、啟動服務和傳檔案，從最久的開始：

- **checkout。** 用 blobless（`filter: blob:none`）或 sparse checkout 之前，先確認 merge base 還算得出來，而且補抓檔案沒有吃掉省下的時間。
- **安裝。** 型別檢查器、瀏覽器只裝在會用到的工作裡。Python 可以改用 `uv`，lockfile 和版本要一致。
- **快取的 key。** 只放真正影響內容的東西：lockfile、patch、工具版本、平台、建置參數。瀏覽器只看 Playwright 版本、作業系統和架構，不要跟著整份 lockfile 失效。
- **快取的安全。** 沒有快取也要能跑完，還原的檔案使用前要核對。[還原的檔案當成不可信的輸入，快取裡不放密鑰](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching)，並限制誰能寫入。效益看傳輸量和還原時間，不看命中率。
- **artifact。** 只上傳後面會用的檔案。執行時需要的檔案和建置工具由不同工作使用時，拆成兩包。
- **行動裝置模擬器。** 換精簡版之前，和原版各跑一次，確認需要的功能都在。

### 在本機先抓便宜的錯誤

給開發者和 AI agent 一個固定指令，跑格式、lint 和相關測試，CI 的檢查照樣保留。換更快的編譯器或型別檢查器時，對同一份程式碼比較錯誤訊息和時間，確認支援所有平台之前保留原本的工具。release 用的編譯器要另外驗證通過才換。

## 3. 把機器的 CPU 用滿

計費看機器開多久，不看用了幾顆 CPU。CPU 閒著時，在同一台機器多跑一個程序。`--no-loadscope-reorder` 需要 pytest-xdist 3.8 以上：

```bash
pytest -n 2 --dist loadfile --no-loadscope-reorder --max-worker-restart=0
```

- `loadfile` 讓同一個檔案留在同一個程序，module fixture 不用重做。`--max-worker-restart=0` 不讓當掉的程序被新編號的程序取代，否則新程序會連到不存在的服務。
- 程序數等於 vCPU 數，先看記憶體夠不夠。
- **每個程序用自己的服務。** 測試只碰自己資料庫裡的資料時，每個程序一個 database 就夠，每個都要有完整的 schema。先搜尋測試有沒有數連線（`pg_stat_activity`）、建立或刪除 role、`FLUSHALL`，有的話要各開一台伺服器：在 workflow 多開一組 service（埠號 +1），在 `conftest.py` 依 `PYTEST_XDIST_WORKER` 的編號調整連線網址的埠號。要在 app 匯入設定之前做完。子程序會繼承環境變數，不能加兩次。只改 workflow 時，兩個程序仍連到同一台，所以同一支 PR 要一起改 `conftest.py`，沒有就新增一個。
- 同一份程式碼至少連跑兩次都過才算完成。程序分到的檔案每次不同，會讓依賴前一個測試資料的測試時好時壞。遇到時先修那些測試，修完之前可以依檔名固定分組，並保持組內順序。

腳本型的檢查可以放背景跑，最後用 `wait` 收每個結束代碼並印出完整輸出。逐一弄壞每支腳本，確認整個工作會變紅。

## 4. 每種工作選合適的機器

每個工作各自進位到整分鐘。只跑幾十秒、不用 Docker、不吃 CPU 的工作改用 `ubuntu-slim`（1 vCPU 的非特權容器，工作上限 15 分鐘）。它會慢十幾秒，在決定等待時間的路徑上時要一起算。幾個相容的短工作也可以合併成一個，每一項仍分開顯示結果。合併前先確認它們不是必要檢查的名稱。

其他工作換大小之前：

- 用代表性的案例量 CPU、記憶體最高點、磁碟、排隊和總時間，同一份程式碼在兩種機器各跑一次。每種工作分開測。
- 記憶體不足或逾時，就換回原本的大小。小機器逾時重跑會更貴。
- private repo 預設用 Linux。標準 macOS 機器的牌價約是 Linux 的 10 倍，只用在必須驗證 macOS 或 iOS 的工作。
- 不要為了便宜換成和正式環境不同的 CPU 架構。

自架或租用的機器要當成獨立的實驗：

1. 先用一台隔離的機器試，確認作業系統、架構、工具和測試資料符合需求。
2. 分開量領到工作、映像檔準備、安裝、執行測試和清理的時間。
3. 證明成功、失敗、取消、清理和兩個工作同時使用都正常，再增加數量。工作排進佇列或機器註冊成功，都不能代表測試能跑。
4. 比價時算進保留時間和閒置時間。

## 5. 最後才加分片

加分片是用錢換時間。先實測一片的固定成本：開機、安裝、啟動服務、migration，以及**每個程序收集全部測試的時間**。最後一項最常漏算。

1. 先合併太小的工作，再平均分配，最後才增加片數。每片要有最低工作量。
2. 用上一次的測試耗時平均分配，例如 pytest-split 的 `pytest --splits N --group I --splitting-algorithm least_duration`。所有分片讀同一份耗時檔，不要各自去讀可能正在更新的快取。
3. 比對新舊分片的測試清單，每個測試的名稱都要對得上。不同模組分開驗證。
4. 最慢的那片和其他最慢的工作差不多時就停。
5. 報告寫明每次少等幾分鐘、多付多少錢、怎麼改回來。

## 6. 減少每次執行的測試（另外同意才做）

這一步的風險是漏掉問題。前五步做完並量過，仍然太慢或太貴才提出。A、B、C 各自取得同意，各自開 PR。

使用者直接要求做這一步時，也不能跳過基準和證明。先說明風險，交出基準和計畫，等使用者看過再動手。C 要先通過影子模式，在那之前 PR 照樣跑全部的測試，範圍再小也一樣。

### A. 清理重複的測試

1. 一次處理一個子系統。先讀產品程式，列出每項行為、保護它的測試，以及哪一種錯誤會讓測試失敗。
2. 刪除或合併之前，指出留下來的哪個測試會抓到同一個錯誤，並弄壞產品程式證明。
3. 不刪唯一的保護。整合測試、各平台測試和資料外洩檢查各自保留。
4. 優先保留驗證行為的測試，合併照抄實作細節的斷言和重複的測試資料。檔名和行數不能說明測試有沒有用。
5. 要控制成長時，替測試行數設上限。超過時先合併，或寫明新增的測試保護哪一種新行為。獨立的回歸測試不受上限限制。

### B. 把可以晚點知道的檢查移到排程

1. PR 的必要檢查和 main 合併後的基本檢查留在原處。只移可以延後的大範圍測試或掃描。
2. 先指定負責人。排程要對指定的 commit 執行，失敗要通知得到人，而且有人處理。
3. 頻率依專案能接受多久才發現問題來訂。保留手動執行和 release 前的完整檢查。
4. 沿用上次的安全掃描結果，要同時符合：輸入沒變、同一個類別、上次成功、沒有過期、掃描規則和 workflow 沒改。

### C. 只跑受影響的測試

用固定規則決定要跑哪些測試：

1. 用確切的 base 和 head 比較差異。刪除的檔案保留舊路徑，改名的檔案保留新舊兩個路徑，並用 base 的對應關係找測試。
2. 列出全部可執行的測試，每筆記檔案、設定、執行環境、平台和準備方式。
3. 依序加入：明確指定的規則、旁邊的測試、反向相依（包含別名和 workspace）、被修改的測試、指定必跑的測試、固定的基本測試。每個被選到的測試都記原因。
4. 一般 import 看不到的相依要寫明：執行時讀檔、測試資料、產生的檔案、動態 import、mock、schema、lockfile、建置設定。後端測試也可能讀文件。可以在 `conftest.py` 監看開檔和列出資料夾，讀到沒登記的檔案就失敗。不要靠 sparse checkout 找漏記，因為掃描整個資料夾的測試會少看檔案，卻仍然是綠的。
5. base、證據、對應關係或清單缺少或不明確，或選到的測試找不到對應的工作或分片資訊時，改跑完整測試。
6. 只有確定沒有事要做時，計畫才可以是空的，而且仍要回報必要檢查的結果。
7. 語言或平台彼此獨立時，可以略過不相關的工作。共用設定或共用測試資料有改，就都要跑。

上線之前要證明它不會漏：

1. 重播過去真的出過錯的修改，確認當時會失敗的測試有被選到，而且因為同樣的原因失敗。案例要包含改測試、改名、刪檔、共用設定、直接讀檔的測試資料，以及紀錄缺少或對不上。每個宣稱支援的執行環境都要做，並經過真正的 workflow 和必要檢查。每次都列出預計執行和實際執行的清單。
2. 先跑影子模式：執行前存下選擇結果，然後照樣跑全部測試，再依測試、設定和執行環境比對。報告漏掉幾個、少跑幾個、分母和缺少的資料。時好時壞的測試和沒有失敗的樣本分開列。這段期間要付完整執行加上記錄的費用。
3. 沒有漏掉不等於不會漏。每次錯誤互相獨立時，看過 n 次有錯的修改都沒漏，95% 信心的漏失率上限約是 3 ÷ n。同一個事故的多次 commit 只算一次。
4. 不能只因為上次是綠的就略過測試。沿用「輸入沒變」的舊結果時，只限審查過的測試，明確指定的規則優先，而且要綁定實際讀過的檔案、執行環境和規則版本。紀錄無效、過期或不完整就重跑。
5. 留一個開關，可以立刻改回全部執行。排程和 release 仍跑完整測試，另外定期抽幾次 PR 跑全部。發現漏掉就通知負責人，並擴大範圍或關掉選擇。

執行前先存測試清單，每個測試結束就追加結果。中斷、沒觀察到、不支援的都記成「未知」。紀錄綁定 commit、工具版本和 lockfile，不能只用檔名合併。相依圖太大而存不下時，保留測試結果，把相依圖標成不可用。

用模型預測或排序測試時，只當影子模式的參考，不能決定 PR 略過什麼。先訂可以接受的漏失率，看結果之前存下預測，再拿模型沒看過的修改和負責範圍，和上面的固定規則比較每個錯誤有沒有被抓到，不要只看 AUC。「先做 A 再做 B」只是順序，不等於 A 會影響 B 的測試結果。第三方選擇工具要用實際安裝的版本測多專案設定、過期的相依圖和不完整的回答，會漏報或接受過期證據的就不用，不支援的環境照原本的方式跑。

## 平行、分片與略過一定要補的檢查

由一個彙總工作當必要檢查，沿用原本必要檢查的名稱。下面任何一條不成立，彙總工作就要失敗：

- 每片都有報告，而且 commit 和 run id 相同。
- 各片收集到的測試清單相同，選到的測試聯集等於全部，彼此不重複。做了步驟 6C 時，「全部」是指這次計畫選到的測試。
- 每個選到的測試都有 setup、call、teardown 的結果。
- 每個程序都正常結束。xdist 不會擋下「跑完最後一個測試後才當掉」的程序，要在 `pytest_testnodedown` 自己檢查：`error` 不是空的、`node` 沒有 `workeroutput`，或裡面的 `exitstatus` 不是 0，任何一個成立就記下來，再到主程序的 `pytest_sessionfinish` 把 `session.exitstatus` 設成 1。程序回報結束之後才當掉的（例如 `atexit` 階段）抓不到，那時測試結果都已經送出。
- 彙總工作用 `if: always()`，並在下載 artifact 之前檢查上游的 `result`。job 被略過時，GitHub 會回報成功，所以取消和略過要分開處理，只有確定沒事要做才能通過。

略過判斷放在 job 層級。用 `paths-ignore` 略過整個 workflow 時，必要檢查會停在 Pending，PR 合不進去。使用 merge queue 時，workflow 也要由 `merge_group` 觸發（[官方說明](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)）。

合併前試過這些情況都會變紅：少一片、空的一片、舊格式的報告、程序當掉。有略過判斷時，再試選到的工作失敗、取消、分類失敗和沒事要做。只有最後兩種可以是綠的，而且分類失敗必須是改跑完整測試並通過。workflow 有排程或手動觸發時，也各跑一次。

## 變快之後冒出來的失敗

1. 先只重跑失敗的測試，並在修改前的版本上重現，分清楚是舊問題還是這次造成的。
2. 找出固定的重現順序，在造成失敗的地方修，例如測試資料、程序或服務的邊界。常見的有：在同一個交易裡重複讀 `pg_stat_activity`（統計資料會被快取）、斷言「不包含某字串」卻掃到亂數 UUID。
3. 產品 bug 先告訴使用者，同意後另開 PR，和加速的改動分開。
4. 和這次無關、又不能馬上修的，把重現方式寫進報告，並問使用者要不要開 issue。

## 量測規則

### 取樣

- 只比同樣工作量的執行：已經跑完、全綠、第一次就跑完、沒有略過的工作。失敗、取消和重跑的成本另外列，它們可能重疊，不要直接相加。
- 有些工作本來就會略過，例如只在失敗時才跑的回報工作。把 `--skip-ok 'notify*'` 加在腳本指令的最後面，它們被略過時仍算完整。名稱用單引號，修改前後用同一份清單，並寫進報告。測試工作不要列。
- 看時間之前，先決定 repo、workflow、事件、UTC 起訖和取樣方式。比較一樣長的期間；不滿一天時，比同樣的 UTC 時段，並留意計費資料會晚到或修正。
- 每一步至少 3 次，寫中位數、範圍和次數。GitHub 機器的速度差異可以超過三成，改善幅度小於這個差異就不能宣稱有效。
- 只改一個變數，其他輸入、斷言、版本、平台和參數都相同。有快取和沒有快取分開量。做不到時，標明是「觀察到的變化」，不能說是這次修改造成的。
- 本機數字只用來挑方向，結論用 CI 上的數字。

### 計算

- 執行時間、計費單位和費用分成三欄。平行工作的時間加起來是用量，不是等待時間。
- 分項加起來要等於總額。記下分頁、查詢上限和對不上的資料。
- 各段時間從每次執行的紀錄算，不要拿兩個中位數相減。
- 分清楚牌價、扣掉免費額度後的實付和合約價，一個月後和帳單核對。組織總額和只有 PR 的部分分開列。宣稱淨節省時，算進換過去的平台、儲存空間和自有機器。
- 推算整月費用時，每個工作先進位再相加，並算進準備、選擇測試、快取傳輸，以及退回完整執行和抽樣的頻率。寫出這些假設。
- 每次工作量不同時，加列「每 100 次 CI 的費用」，略過和取消的執行也算在分母裡。
- 依啟動者看費用時要小心，一個帳號可能替很多人觸發工作。
- 同一個測試檔案在兩種環境執行，算成兩次。
- PR 從開啟到合併的時間另外算，寫明草稿、未合併的 PR 和不滿一期的資料怎麼處理。要扣掉草稿期間，就逐支 PR 扣完再取中位數。CI 變快不能直接推論合併變快。
- 統計測試佔程式碼的比例時，固定 commit、資料夾、檔案類型和排除規則，並列出實際數量。產品程式變多也會讓比例下降。

單看某一次嘗試，用這個唯讀指令：

```bash
gh api --paginate "repos/$repo/actions/runs/$run_id/attempts/$attempt/jobs?per_page=100" \
  --jq '.jobs[] | {id, name, status, conclusion, created_at, started_at, completed_at, labels}'
```

## 交付

每支 PR 附這張表和執行紀錄連結：

| 每次完整 CI | 修改前（N 次） | 修改後（N 次） |
| --- | --- | --- |
| 等待時間（中位數、範圍，滿 20 次再加 p95） | | |
| 其中排隊時間 | | |
| 執行時間（所有工作相加） | | |
| 計費分鐘 | | |
| 牌價 | | |
| 執行的測試／略過的測試 | | |

表格下面寫：改了什麼和原因、保留了哪些檢查、試過哪些退路、抓到或漏掉的失敗、取捨和限制、退回方式、怎麼重新量測。推算值標明是推算，和實測不同時，更正已經寫出去的文件。

最後一份紀錄再加：每一步的數字、試過但沒採用的方法（影響的檢查、數字和原因）、評估後先不做的事、還沒量到的部分，以及依效益、風險和證據排序的下一步。

合併之後指定一個人看是否變慢或漏掉問題。排程和 release 抓到的失敗，要回頭補測試或修正選擇規則。確認實際結果之後，才更新對外寫的節省數字。

## 來源

整合了 Vincent Koc 的 [OpenClaw CI Cost Reduction](https://vincent.build/openclaw-ci-cost-reduction/) 和他的 [tune-ci](https://github.com/vincentkoc/vstack)（MIT 授權）。想看實際案例時再讀原文。

## 量測腳本

在 repo 以外的暫存資料夾存成 `ci_cost.py`。需要 Python 3.9 以上和已登入的 `gh`。它只讀取執行紀錄，不會寫入。「排隊」是工作可以開始之後，等到機器的時間。

```python
"""CI 等待時間、排隊、計費分鐘、牌價。需要已登入的 gh。
ci_cost.py OWNER/REPO runs ID [ID...]                        指定的執行（修改後用）
ci_cost.py OWNER/REPO month WORKFLOW.yml 起日 迄日 [事件]     一段期間（基準用，UTC，含迄日）
日期寫成 YYYY-MM-DD。加上事件名稱（例如 pull_request）就只算那種觸發方式。
--skip-ok 工作名稱：這個工作被略過時，仍算完整執行。放在指令最後，可以重複，* 代表任意文字
"""
import argparse, json, math, re, subprocess, sys, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from statistics import median

# 牌價（美元／分鐘），用之前先核對 docs.github.com/en/billing/reference/actions-runner-pricing
RATE = {"ubuntu-slim": .002, "ubuntu-latest": .006, "ubuntu-24.04": .006, "ubuntu-22.04": .006,
        "ubuntu-24.04-arm": .005, "windows-latest": .010, "windows-2025": .010, "windows-2022": .010,
        "macos-latest": .062, "macos-15": .062, "macos-26": .062}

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
            done = subprocess.run(["gh", "api", f"repos/{args.repo}/{path}"], capture_output=True, text=True)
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

def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def measure(run):
    jobs = pages(f"actions/runs/{run['id']}/jobs?filter=all", "jobs")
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
        green=green, skipped=skipped, blocking=blocking)

if args.mode == "runs":
    runs = [gh(f"actions/runs/{i}") for i in args.ids]
else:
    if args.since > args.until:
        cli.error(f"起日 {args.since} 比迄日 {args.until} 晚")
    event = f"&event={args.event}" if args.event else ""
    days = [args.since + timedelta(d) for d in range((args.until - args.since).days + 1)]
    runs = [r for d in days                          # 逐日查，避開單次查詢 1,000 筆上限
            for r in pages(f"actions/workflows/{args.workflow}/runs?created={d}{event}", "workflow_runs")]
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
if blocked := Counter(n for d in data if d["green"] for n in d["blocking"]):
    print("下面的工作被略過，所以那幾次全綠的執行不算完整。不是測試、而且本來就會略過的，用 --skip-ok 加進來：")
    for name, n in blocked.most_common():
        print(f"  {n:4d} 次  {name}")
if allowed := Counter(n for d in full for n in d["skipped"]):
    print("略過但仍算完整的工作（--skip-ok）：" + "、".join(f"{name} {n} 次" for name, n in allowed.most_common()))
jobs = defaultdict(list)
for d in data:
    for name, sec, mins, _, queue in d["rows"]:
        jobs[name].append((sec, mins, queue))
for name, v in sorted(jobs.items(), key=lambda kv: -sum(x[1] for x in kv[1])):
    print(f"{sum(x[1] for x in v) / total:6.1%}  執行 {median(x[0] for x in v):5.0f} 秒  "
          f"排隊 {median(x[2] for x in v):4.0f} 秒  {len(v):4d} 次  {name}")
```
