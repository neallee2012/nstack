# cut-ci-cost

給 AI coding agent 用的 skill。降低 GitHub Actions 的 CI 等待時間和費用，並保留必要檢查。

它會先量你最近一個月的 CI，把結果和建議給你看，等你同意才開始改。順序是：拿掉重複的工作、把機器的 CPU 用滿、選合適的機器、最後才加分片。這幾步每次都跑完整的測試。

清理重複的測試、把檢查移到排程、只跑受影響的測試，會減少每次執行的內容，要你另外同意才做。

在三個 private repo 使用的結果（每次完整 CI 的中位數，費用用 GitHub 牌價推算）：

| 專案 | 等待時間 | 費用（美元） | 次數（前／後） |
| --- | --- | --- | --- |
| A | 36.8 變 16.0 分 | 0.558 變 0.390 | 155／4 |
| B | 16.6 變 9.8 分 | 0.396 變 0.272 | 68／4 |
| C | 13.9 變 8.3 分 | 0.138 變 0.092 | 250／3 |

修改後的次數還少，你的專案結果也會不同。

## 安裝

需要 Node.js 22.20 以上、Python 3.9 以上，以及已登入的 [`gh`](https://cli.github.com/)。

安裝前請先讀過 [SKILL.md](skills/cut-ci-cost/SKILL.md)，確認你同意 AI 照著做。

```bash
npx skills add neallee2012/cut-ci-cost --skill cut-ci-cost -g
```

`-g` 會裝在你的使用者資料夾，不會在專案裡加檔案。安裝工具是 [skills CLI](https://github.com/vercel-labs/skills)。

## 使用

對你的 AI 說：

```text
用 cut-ci-cost 幫我降低這個 repo 的 CI 等待時間和費用。先只量基準，把結果和建議給我看，我同意後才開始改。
```

## 來源

整合了 Vincent Koc 的 [OpenClaw CI Cost Reduction](https://vincent.build/openclaw-ci-cost-reduction/) 和他的 [tune-ci](https://github.com/vincentkoc/vstack) skill（MIT 授權），再加上三個專案實際做過的步驟、容易出錯的地方和量測腳本。

## 授權

[MIT](LICENSE)，包含 tune-ci 原作者的版權聲明。
