---
name: cut-ci-cost
description: 降低 GitHub Actions 的 CI 等待時間和費用，並保留必要檢查。CI 太慢、太貴、費用突然變高、測試要拆片或平行跑、想只跑受影響的測試時使用。Use to audit or speed up CI, cut Actions cost, or add test selection.
license: MIT
---

# 降低 CI 成本與等待時間

目標是同時降低等待時間和計費分鐘，而且保留必要檢查。先量基準並取得使用者同意，再依序修改。每一步各開一支 PR，量完再做下一步。

步驟 1 到 5 每次都跑完整的測試。步驟 6 會減少每次執行的測試，使用者另外同意才做。

量測指令用 GitHub Actions，範例用 pytest。其他 CI 平台或測試框架照同樣的順序做，換成對應的功能和計費規則。

main 壞掉或 release 檢查失敗時，先修好再用這份 skill。

## 先確認範圍

1. 分清楚使用者要「評估」還是「修改」。評估只交出基準、最大的浪費和建議，不改檔案。
2. 記下要處理的 repo、workflow、觸發事件和機器種類，以及怎樣算成功。
3. 列出 PR、main、排程、平台、安全和 release 的必要檢查，以及每一項在防什麼問題。

## 不能動的東西

- 必要檢查的名稱與內容。
- 測試數量。修改前後都要記「執行幾個、略過幾個」，變少就停下來查。步驟 6 是唯一的例外。
- 斷言。不放寬、不加重試、不加 skip、不加 `continue-on-error`。
- 上版流程依賴的執行紀錄。先查哪些流程會讀 main 的 CI 結果。

會動到上版關卡、套件來源規定或架構的省錢方法，只列出省多少和風險，交給負責人決定。

## 1. 量基準

先讀 workflow、branch ruleset 和 repo 對 CI 的規定，再用文末的腳本量最近 30 天：

```bash
python3 ci_cost.py OWNER/REPO month ci.yml 2026-12-01 2026-12-30                # 整月費用
python3 ci_cost.py OWNER/REPO month ci.yml 2026-12-01 2026-12-30 pull_request   # PR 的等待時間
```

1. 看計費分鐘的佔比，從最大的工作開始。佔比 1% 的工作先不碰。
2. 找出決定等待時間的那條路徑，也就是最晚完成的工作和它等的工作。其他工作再快，等待時間也不會變。
3. 把等待拆開看：等前面的工作、排隊等機器、準備環境、執行測試、最後的彙總。排隊太久要處理的是機器數量，不是測試。
4. 核對腳本裡的單價：[官方單價](https://docs.github.com/en/billing/reference/actions-runner-pricing)。public 和 private repo 的機器規格與計費不同，見[機器規格](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)。
5. 費用突然變高時，比較前後兩段一樣長的期間，依 repo、workflow、機器種類排出增加最多的項目。分開看次數、每次時間和單價。讀完失敗的那次紀錄，再判斷原因是產品、測試資料、資源不足、排隊，還是被新的 commit 取代。
6. 把結果給使用者看，然後停下來等同意：目前的等待時間與費用、最花錢的三個工作、打算做哪幾步、每一步的效益、風險和證據。同意之前不改檔案、不開 PR。腳本只讀取 GitHub 的執行紀錄，不會寫入。
7. 改 repo 設定、修產品程式、開 issue，都不包含在這次同意裡，要另外問。

證據不足以支持安全的改善時，寫明缺什麼、怎麼補，不要硬改。使用者沒有同意自動合併時，PR 開好就停，由使用者合併。

## 2. 拿掉重複的工作

這一步同時省時間和錢，先做。

### 不該啟動的執行

- **被取代的執行。** 同一個 PR 有新的 commit 時，取消舊的執行。用 [`concurrency`](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) 加 `cancel-in-progress`，群組名稱要包含 workflow 和 PR 編號，只取消自己那一條。main、release 和部署不要套用。同一個 workflow 也由 main 觸發時，群組用 `${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}`，讓每次 main 執行自成一組，不會互相取消。
- **太晚才決定略過。** 在分到機器之前就用 job 的 `if` 判斷，不要等 checkout 和安裝完才發現沒事做。判斷出錯或不確定時照跑，或直接失敗。
- **重複的自動審查。** AI 或外部審查也是 CI 工作。每個 commit 最多審一次，PR 有實質修改再要求重審，repo 規定的審查要保留。改成本機審查可以省機器時間，但模型用量要一起算。
- **沒人看的通知工作。** 只在失敗時才需要的回報工作，成功時不要啟動。
- **不必要的先後順序。** 建置或打包很少因為單元測試失敗而白跑時，兩個同時開始，兩個都成功才放行。先查過去失敗幾次，算出白跑的費用。只限不發布、不推映像檔、不部署的工作，發布仍要等測試通過。
- **產生結果比寫入快。** 背景工作越排越多時，先比較排隊時間、每小時完成數、重試和實際產出，不要直接加機器。停止收新工作的時間，要早到足以做完已經領走的工作。
- **fork 和鏡像 repo。** 用不到 CI 就建議使用者關掉 Actions。要打開之前，先檢查繼承來的 `schedule`、`push`、macOS、Windows、大型機器矩陣、部署工作和 Dependabot 設定，估算最壞的每月費用，先停用或縮小不需要的。

### 重複的準備工作

用 `pytest --durations=50 --durations-min=0.05` 分開看 setup、call、teardown，再對最慢的 setup 做 profile。常見的浪費：

| 重複的工作 | 改法 |
| --- | --- |
| 每個測試重建 app，框架重新分析路由 | 重用分析結果，每個測試仍拿到自己的 app 和自己的 override |
| 每個測試重連資料庫再清資料 | 整輪共用一條清理用的連線，測試本身的連線仍每次關掉 |
| 每個測試重新編譯 SQL | 共用 engine 的編譯快取 |
| 每個測試檔重跑整條 migration | 真的跑一次，其他用 `CREATE DATABASE ... TEMPLATE ...` 複製。複製時[來源資料庫不能有其他連線](https://www.postgresql.org/docs/current/manage-ag-templatedbs.html) |
| 每個測試都用 `TRUNCATE` 清小表 | 小表改用 `DELETE`，資料多的表才用 `TRUNCATE`。分界從 1 MB 開始試，用自己的資料量過再定。先確認外鍵順序、RLS、觸發器和序號重設，並檢查清完真的是空的 |
| 測試資料庫每次都等資料寫進磁碟 | 用完就丟的測試資料庫可以關 `fsync`，先量再決定。三個專案裡，一個明顯變快，兩個幾乎沒差。正式資料庫不能關 |
| 測試真的在等計時器 | 控制那個計時器，保留真正的清理路徑和失敗案例 |
| 每個檔案重開測試程序 | 只留下可重用的執行環境，檔案之間重設 mock、計時器、連線、暫存資料和環境變數。單獨跑、一起跑、換順序跑都要過。依賴程序隔離的測試維持隔離 |

共用任何東西之前，先寫測試證明新舊兩條路徑的結果相同，而且狀態不會留給下一個測試。非同步連線綁在建立它的 event loop 上，不能跨 loop 沿用。

### 重複的下載與安裝

分開量 checkout、還原快取、安裝、啟動服務和傳檔案，從最久的開始：

- **checkout。** 用 blobless（`filter: blob:none`）或 sparse checkout 之前，先確認 merge base 還算得出來，而且後續補抓檔案沒有把省下的時間吃掉。
- **安裝。** 只在會用到的工作裡安裝型別檢查器、瀏覽器這類工具。Python 套件可以改用 `uv` 安裝，lockfile 和版本要保持一致。
- **快取的 key。** 放進真正影響內容的東西：lockfile、patch、工具版本、平台、建置參數。瀏覽器下載只看 Playwright 版本、作業系統和架構，不要跟著整份 lockfile 失效。
- **快取的安全。** 保留沒有快取也能跑完的路徑，使用前核對還原的檔案。[還原的檔案要當成不可信的輸入，快取裡不放密鑰](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching)，並限制誰能寫入。
- **快取的效益。** 看傳輸量和還原時間，不要只看命中率。
- **artifact。** 只上傳後面真的有工作會用的檔案。執行時需要的檔案和建置工具由不同工作使用時，拆成兩包。
- **行動裝置模擬器。** 使用精簡版之前，和原版各跑一次，確認測試需要的功能都在。

### 在本機先抓便宜的錯誤

給開發者和 AI agent 一個固定指令，跑格式、lint 和相關測試，CI 的檢查照樣保留。換更快的編譯器或型別檢查器時，對同一份程式碼比較錯誤訊息和時間，確認支援所有平台之前，保留原本的工具當退路。release 用的編譯器要另外驗證通過才換。

## 3. 把機器的 CPU 用滿

計費看機器開多久，不看用了幾顆 CPU。CPU 閒著時，在同一台機器多跑一個程序。pytest 的做法（`--no-loadscope-reorder` 需要 pytest-xdist 3.8 以上）：

```bash
pytest -n 2 --dist loadfile --no-loadscope-reorder --max-worker-restart=0
```

- `loadfile` 讓同一個檔案留在同一個程序，module fixture 不用重做。`--no-loadscope-reorder` 不讓 xdist 重排檔案。`--max-worker-restart=0` 不讓當掉的程序被新編號的程序取代，否則新程序會連到不存在的服務。
- 程序數等於 vCPU 數。改之前看記憶體夠不夠。
- **每個程序用自己的服務。** 先搜尋測試有沒有數連線（`pg_stat_activity`）、建立或刪除 role、`FLUSHALL`。有的話，同一台伺服器開兩個 database 不夠，要各開一台。作法是在 workflow 多開一組 service（埠號 +1），程序依 `PYTEST_XDIST_WORKER` 的編號把連線網址的埠號加上去。要在 app 匯入設定之前做完，子程序會繼承環境變數，不能加兩次。
- 測試只碰自己資料庫裡的資料時，每個程序一個 database 就夠。
- 每個 database 都要有完整的 schema，可以跑 migration，或用 `TEMPLATE` 複製。
- 同一份程式碼至少連跑兩次都過才算完成。程序分到的檔案每次不同，會讓依賴前一個測試資料的測試時好時壞。遇到時先修那些測試。修完之前，可以依檔名固定分組，並保持組內順序。

腳本型的檢查可以放背景跑，最後用 `wait` 收每個結束代碼並印出完整輸出。逐一弄壞每支腳本，確認整個工作會變紅。

故意弄壞的 commit 一律放在用完就丟的分支，不合併，確認變紅後刪掉分支。CI 只由 PR 觸發時，為那個分支開一支草稿 PR，用完關掉。這份 skill 裡每一處「故意弄壞」都照這條做。

## 4. 每種工作選合適的機器

每個工作各自進位到整分鐘。只跑幾十秒、不用 Docker、不吃 CPU 的工作改用 `ubuntu-slim`。它是 1 vCPU 的非特權容器，工作上限 15 分鐘。短工作會變慢十幾秒，若它在決定等待時間的路徑上，要一起算。幾個相容的短工作也可以合併成一個，少付幾次開機和進位，例如把多個幾秒鐘的靜態檢查放在同一個工作，每一項仍分開顯示結果。合併前先確認它們不是必要檢查的名稱。

其他工作換大小之前：

- 用代表性的案例量 CPU、記憶體最高點、磁碟、排隊和總時間。同一份程式碼在兩種機器各跑一次再比較。
- 一種工作的結果不能直接套到另一種。遇到記憶體不足或逾時，就換回原本的大小。小機器逾時重跑會更貴。
- private repo 預設用 Linux。標準 macOS 機器每分鐘的牌價約是標準 Linux 的 10 倍，只用在必須驗證 macOS 或 iOS 的工作。

不要為了便宜換成和正式環境不同的 CPU 架構。

自架或租用的機器要當成獨立的實驗：

1. 先用一台隔離的機器試，確認作業系統、架構、工具和測試資料符合需求。
2. 分開量領到工作、映像檔準備、安裝相依套件、執行測試和清理的時間。
3. 證明成功、失敗、取消、清理和兩個工作同時使用都正常，再增加數量。工作排進佇列，或機器註冊成功，都不能代表測試能跑。
4. 和租用機器比價時，算進保留時間和閒置時間。

## 5. 最後才加分片

加分片是用錢換時間。先實測一片的固定成本：開機、安裝、啟動服務、migration，以及**每個程序收集全部測試的時間**。最後一項最常漏算。

1. 先合併太小的工作，再平均分配，最後才增加片數。每片要有最低工作量，否則省下的時間會花在重複的準備上。
2. 用上一次的測試耗時平均分配，例如 pytest-split 的 `pytest --splits N --group I --splitting-algorithm least_duration`。所有分片讀同一份耗時檔，不要各自去讀可能正在更新的快取。
3. 比對新舊分片的測試清單，每個測試的名稱都要對得上。不同模組仍分開驗證。
4. 分片裡最慢的那片，已經和其他最慢的工作差不多時就停。
5. 報告寫明每次少等幾分鐘、多付多少錢、怎麼改回來。

## 6. 減少每次執行的測試（另外同意才做）

這一步的風險是漏掉問題。先把前五步做完並量過，仍然太慢或太貴才提出。A、B、C 各自取得同意，各自開 PR。

### A. 清理重複的測試

1. 一次處理一個子系統。先讀產品程式，列出每項行為、保護它的測試，以及哪一種錯誤會讓測試失敗。
2. 刪除或合併之前，指出留下來的哪個測試會抓到同一個錯誤。故意弄壞產品程式，確認它真的會紅。
3. 不刪唯一的保護。整合測試、各平台測試和資料外洩檢查各自保留。
4. 優先保留驗證行為的測試，合併照抄實作細節的斷言和重複的測試資料。檔名和行數不能說明測試有沒有用。
5. 要控制成長時，替測試行數設上限。超過時先合併，或寫明新增的測試保護哪一種新行為。獨立的回歸測試可以不受上限限制。

### B. 把可以晚點知道的檢查移到排程

1. PR 的必要檢查和 main 合併後的基本檢查留在原處。只移真的可以延後的大範圍測試或掃描。
2. 移之前先指定負責人。排程要對指定的 commit 執行，失敗要通知得到人，而且有人處理。
3. 頻率依專案能接受多久才發現問題來訂。保留手動執行和 release 前的完整檢查。
4. 沿用上次的安全掃描結果，要同時符合：輸入沒變、同一個類別、上次成功、沒有過期。掃描規則或 workflow 改了，就要重跑。

### C. 只跑受影響的測試

用固定規則決定要跑哪些測試，不確定時就多跑：

1. 用確切的 base 和 head 比較差異。刪除的檔案保留舊路徑，改名的檔案保留新舊兩個路徑，並用 base 的對應關係找測試。
2. 列出全部可執行的測試，每筆記檔案、設定、執行環境、平台和準備方式。
3. 依序加入：明確指定的規則、旁邊的測試、反向相依（包含別名和 workspace）、被修改的測試、指定必跑的測試、固定的基本測試。每個被選到的測試都要記原因。
4. 一般 import 看不到的相依要寫明：執行時讀檔、測試資料、產生的檔案、動態 import、mock、schema、lockfile、建置設定。後端測試也可能讀文件。要防止漏記，可以在 `conftest.py` 監看開檔和列出資料夾，讀到沒登記的檔案就失敗。不要靠 sparse checkout 找漏記，因為掃描整個資料夾的測試會少看檔案，卻仍然是綠的。
5. base、證據、對應關係或清單缺少或不明確時，改跑完整測試。選到的測試找不到對應的工作或分片資訊時也一樣。分類程式出錯時，跑更大的範圍或直接失敗。
6. 只有確定沒有事要做時，計畫才可以是空的，而且仍要回報必要檢查的結果。main 不做選擇，跑原本該跑的全部測試。
7. 語言或平台彼此獨立時，可以略過不相關的工作。共用設定或共用測試資料有改，就都要跑。

上線之前要證明它不會漏：

1. 重播過去真的出過錯的修改，確認當時會失敗的測試有被選到，而且因為同樣的原因失敗。案例要包含改測試、改名、刪檔、共用設定、直接讀檔的測試資料和清單缺漏。例如把測試直接讀取的 JSON 改名，在還沒登記相依之前應該跑完整測試，登記之後應該選到那個測試，再故意弄壞那份資料，確認測試會紅。每個宣稱支援的執行環境都要做。紀錄缺少或對不上的情況，要經過真正的 workflow 和必要檢查來驗證。每次重播都列出預計執行和實際執行的清單。
2. 先跑影子模式：執行前就把選擇結果存下來，然後照樣跑全部測試，再依測試、設定和執行環境比對。報告漏掉幾個、少跑幾個、分母和缺少的資料。時好時壞的測試和沒有失敗的樣本分開列。影子模式期間要付完整執行加上記錄的費用。
3. 沒有漏掉不等於不會漏，也不能只因為上次是綠的就略過測試。每次錯誤互相獨立時，看過 n 次有錯的修改都沒漏，95% 信心的漏失率上限約是 3 ÷ n，例如 300 次仍可能有約 1%。同一個事故的多次 commit 只算一次。
4. 沿用「輸入沒變」的舊結果時，只限審查過的測試，明確指定的規則優先，而且要綁定實際讀過的檔案、執行環境和規則版本。紀錄無效、過期或不完整就重跑。
5. 上線時留一個開關，可以立刻改回全部執行。排程和 release 仍跑完整測試，另外定期抽幾次 PR 跑全部。發現漏掉就通知負責人，並擴大範圍或關掉選擇。

紀錄要能用來查證：

- 執行前先存測試清單，每個測試結束就追加結果。中斷、沒觀察到、不支援的都記成「未知」。
- 紀錄綁定 commit、工具版本和 lockfile，不能只用檔名合併。
- 相依圖太大而存不下時，保留測試結果，把相依圖標成不可用。

用模型排序或預測測試時，只當影子模式的參考，不要用它決定 PR 略過哪些測試。先訂好可以接受的漏失率，在結果出來之前存下預測，再用沒看過的修改和負責人，和上面的固定規則比較。AUC 高不代表抓得到真的錯誤，也要比每個錯誤有沒有被抓到。採用第三方選擇工具前，用實際安裝的版本測多專案設定、過期的相依圖和故意不完整的回答。「先做 A 再做 B」只是順序，不等於 A 會影響 B 的測試結果。會漏報、接受過期證據或不支援必要執行環境的工具就不用，或只用在它支援的環境，其他照原本的方式跑。

## 平行、分片與略過一定要補的檢查

由一個彙總工作當必要檢查，並沿用原本必要檢查的名稱。不改 ruleset，非改不可時停下來請使用者決定。下面任何一條不成立，彙總工作就要失敗：

- 每片都有報告，而且 commit 和 run id 相同。
- 各片收集到的測試清單相同，選到的測試聯集等於全部，彼此不重複。做了步驟 6C 時，「全部」是指這次計畫選到的測試。
- 每個選到的測試都有 setup、call、teardown 的結果。
- 每個程序都正常結束。xdist 不會擋下「跑完最後一個測試後才當掉」的程序，要在 `pytest_testnodedown` 自己檢查：`error` 不是空的、`node` 沒有 `workeroutput`，或裡面的 `exitstatus` 不是 0，任何一個成立就記下來，再到主程序的 `pytest_sessionfinish` 把 `session.exitstatus` 設成 1，讓這片失敗。
- 彙總工作用 `if: always()`，並在下載 artifact 之前檢查上游的 `result`。job 被略過時，GitHub 會回報成功。取消和略過要分開處理，只有確定沒事要做才能通過。

略過判斷放在 job 層級。用 `paths-ignore` 略過整個 workflow 時，必要檢查會停在 Pending，PR 合不進去。使用 merge queue 時，workflow 也要由 `merge_group` 觸發（[官方說明](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)）。

合併前故意弄壞一次：少一片、空的一片、舊格式的報告、程序當掉。有略過判斷時，再試分類失敗、沒事要做、選到的工作失敗和取消。除了「沒事要做」，以及分類失敗後改跑完整測試並通過，每一種都要變紅。workflow 有排程或手動觸發時，也各跑一次。

## 變快之後冒出來的失敗

1. 先只重跑失敗的測試，並在修改前的版本上重現，分清楚是舊問題還是這次造成的。
2. 找出固定的重現順序。產品 bug 先告訴使用者，同意後另開 PR 修，和加速的改動分開。
3. 在造成失敗的地方修，例如測試資料、程序或服務的邊界。測試寫錯就修測試。常見的有：在同一個交易裡重複讀 `pg_stat_activity`（統計資料會被快取）、斷言「不包含某字串」卻掃到亂數 UUID。
4. 和這次無關、又不能馬上修的，把重現方式寫進報告，並問使用者要不要開 issue。

## 量測規則

### 取樣

- 還沒跑完的執行不取數字。
- 只比同樣工作量的執行：全綠、第一次就跑完、沒有略過的工作。失敗、取消和重跑的成本另外列，它們可能重疊，不要直接相加。
- 先決定 repo、workflow、事件、UTC 起訖和取樣方式，再看時間。比較一樣長的期間；不滿一天時，比同樣的 UTC 時段，並留意計費資料會晚到或修正。
- 每一步至少 3 次，寫中位數、範圍和次數。GitHub 機器的速度差異可以超過三成，改善幅度小於這個差異就不能宣稱有效。
- 只改一個變數，其他輸入、斷言、版本、平台和參數都相同。有快取和沒有快取要分開量。
- 做不到同樣條件的重跑時，標明是「觀察到的變化」，不能說是這次修改造成的。
- 本機數字只用來挑方向，結論用 CI 上的數字。

### 計算

- 分項加起來要等於總額。記下分頁、查詢上限和對不上的資料。
- 執行時間、計費單位和費用分成三欄。平行工作的時間加起來是用量，不是等待時間。
- 各段時間要從每次執行的紀錄算，不要拿兩個中位數相減。
- 分清楚牌價、扣掉免費額度後的實付和合約價。牌價不是帳單，一個月後再對一次。組織總額和只有 PR 的部分分開列。宣稱淨節省時，要算進換過去的平台、儲存空間和自有機器。
- 推算整月費用時，每個工作先進位再相加，並算進準備、選擇測試、快取傳輸，以及退回完整執行和抽樣的頻率。寫出這些假設。
- 每次工作量不同時，加列「每 100 次 CI 的費用」，略過和取消的執行也算在分母裡。
- 依啟動者看費用時要小心，一個帳號可能替很多人觸發工作。
- 測試數量要把同一個檔案在兩種環境的執行算成兩次。

### 其他指標

- PR 從開啟到合併的時間另外算，寫明草稿、未合併的 PR 和不滿一期的資料怎麼處理。要扣掉草稿期間，就逐支 PR 扣完再取中位數。CI 變快不能直接推論合併變快。
- 統計測試佔程式碼的比例時，固定 commit、資料夾、檔案類型和排除規則，並同時列出實際數量。產品程式變多也會讓比例下降。

每一步都分開記，推算值標明是推算。估算和實測不同時，更正已經寫出去的文件。

單看某一次執行的某一次嘗試，用這個唯讀指令：

```bash
gh api --paginate "repos/$repo/actions/runs/$run_id/attempts/$attempt/jobs?per_page=100" \
  --jq '.jobs[] | {id, name, status, conclusion, created_at, started_at, completed_at, labels}'
```

## 交付

每支 PR 附這張表和執行紀錄連結：

| 每次完整 CI | 修改前（N 次） | 修改後（N 次） |
| --- | --- | --- |
| 等待時間 | 中位數、p95 | 中位數、範圍，滿 20 次再加 p95 |
| 其中排隊時間 | | |
| 執行時間（所有工作相加） | | |
| 計費分鐘 | | |
| 牌價 | | |
| 執行的測試 | | |
| 略過的測試 | | |

表格下面寫：改了什麼和原因、保留了哪些檢查、試過哪些退路、抓到或漏掉的失敗、取捨和限制、退回方式、怎麼重新量測。

最後一份紀錄再加：每一步的數字、試過但沒採用的方法、評估後先不做的事、還沒量到的部分。只做評估時，交出基準、最大的浪費，以及依效益、風險和證據排序的下一步。

持續調整時，每個候選做法記下影響的檢查、數字、決定和退回方式。

合併之後指定一個人看是否變慢或漏掉問題。排程和 release 抓到的失敗，要回頭補測試或修正選擇規則。確認實際結果之後，才更新對外寫的節省數字。

參考數字（三個 private repo，2026-12，每次完整 CI 的中位數，費用是牌價）：

| 專案 | 等待時間 | 費用（美元） | 次數（前／後） |
| --- | --- | --- | --- |
| A | 36.8 變 16.0 分 | 0.558 變 0.390 | 155／4 |
| B | 16.6 變 9.8 分 | 0.396 變 0.272 | 68／4 |
| C | 13.9 變 8.3 分 | 0.138 變 0.092 | 250／3 |

三個專案做的步驟不完全相同。A 有約 17,400 個 pytest 測試，沒有做步驟 6，計費由 93 變 67 分鐘。其中第 2 步降到 26 到 30 分，第 3、4 步降到約 20 分，第 5 步降到 16 分但計費由 57 增為 67 分鐘。別的專案不會一樣。

## 原文案例

這份 skill 整合了 Vincent Koc 的 [OpenClaw CI Cost Reduction](https://vincent.build/openclaw-ci-cost-reduction/) 和他的 [tune-ci](https://github.com/vincentkoc/vstack)（MIT 授權）。下面是原文引用的案例，想看別人怎麼做時才讀。它們是特定 repo 當時的做法，套用前先在自己的 repo 量過。

| 主題 | 原文段落 | 案例 |
| --- | --- | --- |
| 清理測試（6A） | [做法與提示詞](https://vincent.build/openclaw-ci-cost-reduction/#cleanup)、[統計方法](https://vincent.build/openclaw-ci-cost-reduction/#test-census-method) | [成長上限](https://github.com/openclaw/openclaw/pull/182230)、[後來的上限規則](https://github.com/openclaw/openclaw/blob/a7d05c7af04aa17ac57c994da238d0c60f058ca6/docs/ci/local-proof.md)、[刪測試並證明仍抓得到錯](https://github.com/openclaw/openclaw/pull/191917)、[修逾時的測試](https://github.com/openclaw/openclaw/pull/143130) |
| 排程與觸發（2、6B） | [PR、main、排程分工](https://vincent.build/openclaw-ci-cost-reduction/#foreground-background)、[main 的切換方式](https://vincent.build/openclaw-ci-cost-reduction/#main-policy-source) | [延後啟動被取代的執行](https://github.com/openclaw/openclaw/pull/95681)、[CodeQL 改排程](https://github.com/openclaw/openclaw/pull/191097)、[沿用 CodeQL 結果的條件](https://github.com/openclaw/openclaw/pull/191805)、[release 完整驗證](https://github.com/openclaw/openclaw/blob/a7d05c7af04aa17ac57c994da238d0c60f058ca6/.github/workflows/full-release-validation-nightly.yml)、[AXorcist](https://github.com/openclaw/AXorcist/pull/107)、[Peekaboo](https://github.com/openclaw/Peekaboo/pull/1162)、[限制背景工作的數量](https://github.com/openclaw/clawhub/pull/3982)、[成功時不跑失敗回報](https://github.com/openclaw/openclaw/pull/191007) |
| 審查只做一次（2） | [審查規則與本機指令](https://vincent.build/openclaw-ci-cost-reduction/#review) | [ClawSweeper](https://github.com/openclaw/clawsweeper)、[AutoReview](https://github.com/openclaw/agent-skills/tree/main/skills/autoreview) |
| 本機先檢查（2） | [本機檢查與工具驗證](https://vincent.build/openclaw-ci-cost-reduction/#local-checks) | [換型別檢查器，本機 447 秒變 64 秒](https://github.com/openclaw/openclaw/pull/175711) |
| 準備與下載（2） | [準備與重用](https://vincent.build/openclaw-ci-cost-reduction/#setup) | [blobless checkout](https://github.com/openclaw/openclaw/blob/a7d05c7af04aa17ac57c994da238d0c60f058ca6/.github/workflows/ci-test-timings-refit.yml)、[只取兩個檔案的 checkout](https://github.com/morluto/rea/pull/14940)、[拆分 artifact](https://github.com/openclaw/openclaw/pull/195767)、[少傳測試資料](https://github.com/morluto/rea/pull/18448)、[可攜的建置快取](https://github.com/morluto/rea/pull/14307)、[Playwright 快取](https://github.com/openclaw/clawhub/pull/4247)、[綁定來源的套件檔](https://github.com/openclaw/fs-safe/pull/1041)、[只在需要時裝型別檢查器](https://github.com/openclaw/agent-skills/pull/349) |
| 重用程序與模擬器（2） | 同上 | [重用測試程序](https://github.com/openclaw/openclaw/pull/196117)、[縮小計時測試的資料](https://github.com/openclaw/openclaw/pull/195817)、[SimSlim](https://github.com/MobAI-App/simslim)、[模擬器準備](https://github.com/openclaw/openclaw/blob/27af6ba36d11d10566950173ed7720f984aa920d/scripts/ios-simulator-prepare.sh)、[和原版比較](https://github.com/openclaw/openclaw/blob/27af6ba36d11d10566950173ed7720f984aa920d/scripts/ios-release-e2e.ts) |
| 機器大小（4） | [合併、平衡、大小](https://vincent.build/openclaw-ci-cost-reduction/#runner)、[單價算法](https://vincent.build/openclaw-ci-cost-reduction/#price)、[試算](https://vincent.build/openclaw-ci-cost-reduction/#fig4) | [機器減半：估計便宜 41.7%，由 17 分 54 秒變 20 分 51 秒，兩次有同一個失敗](https://github.com/openclaw/openclaw/pull/167021)、[記憶體不足所以換回大機器](https://github.com/openclaw/openclaw/pull/194271)、[只有模擬測試用小機器](https://github.com/openclaw/acpx/pull/979)、[費用模型](https://github.com/openclaw/openclaw/pull/191229)、[排隊很久的 lint](https://github.com/openclaw/openclaw/actions/runs/40567272360/job/122414111839) |
| 分片（5） | [前後時間軸](https://vincent.build/openclaw-ci-cost-reduction/#fig-real-traces) | [合併工作](https://github.com/openclaw/openclaw/pull/95649)、[平衡：最慢的工作 403 秒變 300 秒，兩次是不同 commit](https://github.com/openclaw/openclaw/pull/104472)（[修改前](https://github.com/openclaw/openclaw/actions/runs/29152646175)、[修改後](https://github.com/openclaw/openclaw/actions/runs/29154172407)）、[Windows 依測試名稱分片](https://github.com/openclaw/agent-skills/pull/278) |
| 選擇測試（6C） | [規則](https://vincent.build/openclaw-ci-cost-reduction/#selection)、[範例](https://vincent.build/openclaw-ci-cost-reduction/#fig2) | [CI workflow](https://github.com/openclaw/openclaw/blob/a7d05c7af04aa17ac57c994da238d0c60f058ca6/.github/workflows/ci.yml)、[對應關係與 import](https://github.com/openclaw/openclaw/blob/a7d05c7af04aa17ac57c994da238d0c60f058ca6/scripts/test-projects.test-support.mts)、[計畫產生器](https://github.com/openclaw/openclaw/blob/a7d05c7af04aa17ac57c994da238d0c60f058ca6/scripts/lib/ci-changed-node-test-plan.mts)、[修正選太多：工作由 105 個變 21 個](https://github.com/openclaw/openclaw/pull/195392)、[依語言選擇](https://github.com/openclaw/openclaw/pull/193865)。三次實跑：[4,018 筆選 15](https://github.com/openclaw/openclaw/actions/runs/42312466737)、[4,480 筆選 16](https://github.com/openclaw/openclaw/actions/runs/42312163596)、[6,895 筆選 97](https://github.com/openclaw/openclaw/actions/runs/42315120712) |
| 影子模式與模型（6C） | [實驗](https://vincent.build/openclaw-ci-cost-reduction/#frozen)、[模型的限制](https://vincent.build/openclaw-ci-cost-reduction/#model)、[略過的條件](https://vincent.build/openclaw-ci-cost-reduction/#skip)、[試過的工具](https://vincent.build/openclaw-ci-cost-reduction/#tried) | [實驗說明](https://github.com/openclaw/openclaw/blob/ed770a5d518908df030196c3aaab7dbdff3c3fae/docs/ci/adaptive-testing.md)、[先存清單](https://github.com/openclaw/openclaw/pull/191827)、[相依圖過大](https://github.com/openclaw/openclaw/pull/191931)、[執行前存預測](https://github.com/openclaw/openclaw/pull/192574)、[正確的 base](https://github.com/openclaw/openclaw/pull/192669)、[壓縮相依紀錄](https://github.com/openclaw/openclaw/pull/192704)、[歷史失敗案例](https://github.com/openclaw/openclaw/pull/198330)、[Mozilla 的做法](https://hacks.mozilla.org/2020/07/testing-firefox-more-efficiently-with-machine-learning/) |
| 量測與結論 | [用量](https://vincent.build/openclaw-ci-cost-reduction/#compute-usage)、[費用帳](https://vincent.build/openclaw-ci-cost-reduction/#ledger)、[工作組成](https://vincent.build/openclaw-ci-cost-reduction/#fig-workflow-mix)、[回饋時間](https://vincent.build/openclaw-ci-cost-reduction/#feedback)、[每週取樣](https://vincent.build/openclaw-ci-cost-reduction/#weekly-method)、[PR 時間算法](https://vincent.build/openclaw-ci-cost-reduction/#flow-method) | [結論的適用範圍](https://vincent.build/openclaw-ci-cost-reduction/#results)、[改動時間表](https://vincent.build/openclaw-ci-cost-reduction/#history)、[GitHub job API](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) |

## 量測腳本

在 repo 以外的暫存資料夾存成 `ci_cost.py`。需要 Python 3.9 以上和已登入的 `gh`。「排隊」是工作可以開始之後，等到機器的時間。

```python
"""CI 等待時間、排隊、計費分鐘、牌價。需要已登入的 gh。
ci_cost.py OWNER/REPO runs ID [ID...]                 指定的執行（修改後用）
ci_cost.py OWNER/REPO month WORKFLOW.yml 起日 迄日     一段期間（基準用，UTC，含迄日）
month 最後可以再加事件名稱，例如 pull_request，只算那種觸發方式
"""
import json, math, subprocess, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from statistics import median

# 牌價（美元／分鐘），用之前先核對 docs.github.com/en/billing/reference/actions-runner-pricing
RATE = {"ubuntu-slim": .002, "ubuntu-latest": .006, "ubuntu-24.04": .006, "ubuntu-22.04": .006,
        "ubuntu-24.04-arm": .005, "windows-latest": .010, "windows-2025": .010, "windows-2022": .010,
        "macos-latest": .062, "macos-15": .062, "macos-26": .062}
if len(sys.argv) < 4 or sys.argv[2] not in ("runs", "month") or sys.argv[2] == "month" and len(sys.argv) not in (6, 7):
    sys.exit(__doc__)
REPO, MODE, *ARGS = sys.argv[1:]

def gh(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"]))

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
    return dict(
        id=run["id"], rows=rows, mins=sum(r[2] for r in rows), usd=sum(r[3] for r in rows),
        wait=(end - when(run["run_started_at"])).total_seconds() / 60 if end else 0,
        # 等待時間只看「一次跑完、全綠、沒有略過任何工作」的執行，才是同樣的工作量
        full=run["conclusion"] == "success" and run["run_attempt"] == 1 and len(ran) == len(jobs))

if MODE == "runs":
    runs = [gh(f"actions/runs/{i}") for i in ARGS]
else:
    wf, since, until = ARGS[0], *map(date.fromisoformat, ARGS[1:3])
    event = f"&event={ARGS[3]}" if len(ARGS) > 3 else ""
    days = [since + timedelta(d) for d in range((until - since).days + 1)]
    runs = [r for d in days                          # 逐日查，避開單次查詢 1,000 筆上限
            for r in pages(f"actions/workflows/{wf}/runs?created={d}{event}", "workflow_runs")]
if unfinished := [r["id"] for r in runs if r["status"] != "completed"]:
    sys.exit(f"還沒跑完，先不要取數字：{unfinished}")
with ThreadPoolExecutor(16) as pool:
    data = list(pool.map(measure, runs))

total = sum(d["mins"] for d in data)
print(f"全部 {len(data)} 次：{total:,} 計費分鐘，US${sum(d['usd'] for d in data):.2f}")
full = [d for d in data if d["full"]]
if full:
    wait = sorted(d["wait"] for d in full)
    print(f"完整 {len(full)} 次：等待中位數 {median(wait):.1f} 分"
          f"（{wait[0]:.1f} 到 {wait[-1]:.1f}，p95 {wait[math.ceil(len(wait) * .95) - 1]:.1f}），"
          f"計費中位數 {median(d['mins'] for d in full):.0f} 分，US${median(d['usd'] for d in full):.3f}，"
          f"執行時間相加的中位數 {median(sum(r[1] for r in d['rows']) for d in full) / 60:.0f} 分")
else:
    print("沒有「全綠且沒有略過工作」的執行；若有固定會略過的工作，請在 measure 的 full 條件排除它")
jobs = defaultdict(list)
for d in data:
    for name, sec, mins, _, queue in d["rows"]:
        jobs[name].append((sec, mins, queue))
for name, v in sorted(jobs.items(), key=lambda kv: -sum(x[1] for x in kv[1])):
    print(f"{sum(x[1] for x in v) / total:6.1%}  執行 {median(x[0] for x in v):5.0f} 秒  "
          f"排隊 {median(x[2] for x in v):4.0f} 秒  {len(v):4d} 次  {name}")
```
