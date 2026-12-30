# Agent Duet 4.0.2

在同一台電腦上，把你正在用的 **Codex** 和 **Claude Code** 對話配成一組。兩邊保留各自的討論脈絡，共用一個專案信箱，可以分工寫程式、互相驗收，或輪流照看長時間執行的實驗。

[![Tests](https://github.com/JasonLiaoJCS/agent-duet/actions/workflows/tests.yml/badge.svg)](https://github.com/JasonLiaoJCS/agent-duet/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-stdlib%20only-16796F)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

[安裝](#install) · [設定 Hooks](#hooks) · [配對](#try) · [日常協作](#phrases) · [訊息與已讀](#delivery) · [實驗排班](#shifts) · [維護](#maintenance) · [排錯](#help) · [English](#english)

**開配口令**　`Agent Duet 開配 〈你自己選的數字〉`

例如，你選了 `0427`，就在要配成一組的 Codex 和 Claude Code 對話各貼一次同一句話。

```text
Agent Duet 開配 0427
```

**同一組用相同的碼，不同組用不同的碼。** 可自選 1 到 32 位半形數字，保留前導零。以下三組能同時配對，先開哪一邊都可以。

| 專案 | 貼到該專案的 Codex 對話 | 貼到該專案的 Claude Code 對話 |
|---|---|---|
| Final Project | `Agent Duet 開配 0427` | `Agent Duet 開配 0427` |
| ML 競賽 | `Agent Duet 開配 90518` | `Agent Duet 開配 90518` |
| 個人網站 | `Agent Duet 開配 7` | `Agent Duet 開配 7` |

在同一台電腦、同一使用者帳號下，請在十分鐘內完成每組配對。兩邊可以有不同標題。每個專案使用獨立資料夾，至少一邊知道該專案的路徑即可。[配對規則與驗收](#try)

也可以在口令後直接交代分工。例如，要修一個只能在特定 CSV 檔重現的問題，可以這樣說。

| 對 Codex 說 | 對 Claude Code 說 |
|---|---|
| Agent Duet 開配 0427。請修目前專案的 CSV 匯入功能，只改解析器。修好後把 commit 和測試結果傳給 Claude。 | Agent Duet 開配 0427。請用空欄、逗號和跨行引號找出最小反例，傳給 Codex。等修好後，用同一組資料驗收。 |

兩邊會互傳工作需要的資訊。你可以繼續在任一邊補充要求，或直接問「哪個案例還沒過？」

<a id="install"></a>
## 1. 安裝

兩個對話需要在同一台電腦上，使用同一個帳號的 Agent Duet 資料目錄。先準備 **Python 3.10 以上、Git、[Codex CLI](https://www.npmjs.com/package/@openai/codex) 和 [Claude Code](https://code.claude.com/docs)**，並在兩個 CLI 登入。桌面 App 和 CLI 的登入狀態可能不同。

選一種方式安裝。下列指令會從 GitHub 下載並執行腳本，可以先查看 [PowerShell 腳本](get.ps1) 或 [Shell 腳本](get.sh)。

**Windows · PowerShell**

```powershell
irm https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.ps1 | iex
```

**macOS / Linux · 終端機**

```sh
curl -fsSL https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.sh | sh
```

**手動安裝或自訂選項**

```sh
git clone https://github.com/JasonLiaoJCS/agent-duet.git
cd agent-duet
python -X utf8 agent-duet/scripts/install.py
```

若系統使用 `python3`，將後續指令中的 `python` 換成 `python3`。也可以執行 `agent-duet/install-windows.cmd` 或 `sh agent-duet/install.sh`。

安裝程式會備份要修改的設定，將 skill 複製到兩邊，註冊本機 MCP 工具和 hooks，再列出 CLI 登入與註冊結果。只安裝一家 CLI 時，可以使用信箱和該家的獨立諮詢。完整雙向配對需要兩家 CLI。

<a id="hooks"></a>
## 2. 讓工作中的對話自動收到訊息

Hook 是 App 在特定時機自動執行的小程式。例如 Codex 跑測試的時候，Claude 寄來一個反例。測試一結束，`PostToolUse` 就能提醒 Codex 去讀信，接著在同一回合處理。

### 新電腦首次設定

1. **看安裝結果。** 兩邊各有五個預設 hooks，由安裝程式自動註冊。如果看到 `Codex verified all five`，直接跳到第 3 步。
2. **在 Codex 審閱指令。** 開啟「設定 → Hooks」，或在 Codex CLI 輸入 `/hooks`。確認以下五項的指令都指向本機安裝的 `agent-duet/scripts/steer.py hook codex`，再信任已審閱的項目。指令有變更時可能需要重新審閱。[Codex hooks 官方說明](https://developers.openai.com/codex/hooks/)
3. **回到兩個對話。** 若看不到工具，重新載入 MCP 或重開原對話。說「檢查一下 agent-duet」，確認兩個 CLI 都已登入。Claude Code 會載入自己的 hook 設定。

| 事件 | 執行時機 | 用途 |
|---|---|---|
| `SessionStart` | 開啟或恢復對話 | 找回專案、搭檔和未讀數 |
| `UserPromptSubmit` | 送出提示 | 標記忙碌，配對時提供本對話識別碼 |
| `PostToolUse` | 工具執行完畢 | 檢查新信並提醒收件方 |
| `Stop` | 回合準備結束 | 補查尚未送進回合的交辦 |
| `SessionEnd` | 關閉對話 | 記錄離線狀態 |

<details>
<summary>選用功能：手動中斷 Codex 後，讓搭檔知道這一輪已停止</summary>

支援 `Interrupt` 的 Codex 可以在使用者手動中斷回合時把狀態改回閒置。這項設定不會重啟被中斷的工作。先完成上面五項設定，再從儲存庫根目錄執行下列指令，並在 Codex 審閱新增的 `Interrupt` 項目。

```sh
python -X utf8 agent-duet/scripts/steer.py interrupt on
```

將 `on` 換成 `off` 即可單獨移除。這項功能只辨識 App 實際發出的中斷事件，斷電和用量耗盡未必會發出事件。

</details>

<a id="try"></a>
## 3. 配對與雙向驗收

在 Codex 與 Claude Code 的原對話各輸入一次 **「Agent Duet 開配 0427」**。至少一邊知道專案路徑即可。若目前對話開在臨時資料夾，直接說「Agent Duet 開配 0427，專案在 D:\demo」。

- **自己選碼**　可用 1 到 32 位半形數字。`0427` 和 `427` 是不同的碼。第一邊登記後，另一邊須在十分鐘內加入。配對成功後靠對話身分持續連線，不需要反覆輸入配對碼。
- **自動產生**　不想自己選碼時，第一邊只說「Agent Duet 開配」，把它回覆的完整口令貼到另一邊。若要取消邀請，可以說「撤回配對碼 0427」。
- **專案與身分**　雙方都沒指定專案時，先用私人信箱。兩邊明確指定不同路徑時會停止配對。同一專案根目錄限一組活躍搭檔。需要第二組同時改程式時，建議使用另一個 Git worktree。
- **找回原對話**　重新開啟原對話，說「找回我的配對」。改標題不影響身分。另開同名視窗會有新的識別碼。[完整配對規則](agent-duet/references/pairing.md)

**第一次建議做個小測試。** 在 Codex 工作時請 Claude「傳一組驗證碼給 Codex，請它回傳原碼和現在的任務」。先別按 Steer。收到回覆後換方向再測一次。看到 `steered` 表示提醒已交進回合，核對驗證碼和任務內容可以確認對方確實讀過。

<a id="phrases"></a>
## 4. 分工、交班與收工

### 選擇合作方式

| 想完成的工作 | 怎麼說 | 誰來做 |
|---|---|---|
| 沿用兩邊已討論過的設計 | 「Agent Duet 開配 0427，你負責實作，請搭檔找反例。」 | 兩個現有對話 |
| 只要一次獨立意見 | 「請另一家唯讀審查解析器，列出會失敗的輸入。」 | 新開一個有時限的 CLI 工作 |
| 交給兩邊輪流完成與驗收 | 「在背景把匯入功能做完，所有測試通過且文件有範例才能收工。」 | 背景執行器啟動獨立 CLI |

獨立諮詢預設唯讀，曾選擇工作模式的安裝會保留原設定。背景執行有寫入權限，預設上限為 40 輪、8 小時，進度寫在 `.agent-duet/AUTOPILOT.md`。同一專案已有原對話合作或排班時，先暫停再交給背景執行。[獨立諮詢](agent-duet/references/collaboration.md) · [背景執行](agent-duet/references/autonomy.md)

### 隨時可以說的話

| 你想做什麼 | 可以直接這樣說 |
|---|---|
| 看進度 | 目前進度？請列出誰在改哪些檔案、還缺什麼驗收證據。 |
| 通知搭檔 | 把這個反例交給 Claude，請它用同一個 commit 重跑。 |
| 等回覆 | 等 Claude 回報結果，再決定要不要合併。 |
| 改方向 | 先停下匯出功能，兩邊集中修匯入。 |
| 處理難題 | 這個用旗艦模型，請另一家檢查證明的第三步。 |
| 交班 | 整理今天做了什麼、測了哪個版本、明天從哪裡接。 |
| 暫停與繼續 | 先暫停。／繼續昨天的合作，先確認未讀信件。 |
| 結束 | agent-duet 收工，告訴我哪些工作已停、還有什麼在跑。 |
| 了解所有操作 | agent-duet 可以做什麼？ |

暫停會保留信箱與交班紀錄。收工會停止排班及自動喚醒，取消受管理的工作，釋放分工並保存進度。別的視窗裡已開始的回合可能仍在結束中，請看收工回報。

<a id="delivery"></a>
## 5. 確認對方有沒有收到

交辦、審查、決策、結果與取消會請求投遞。一般進度留言留在信箱，對方工作中仍可收到提醒，閒置時不會因此多開一輪。

| 對方的狀態 | 訊息如何送達 |
|---|---|
| 正用 `duet_wait` 等信 | 信件直接從當前工具返回。每次最多等 540 秒 |
| 正在工作 | Codex 能連到目前的 App Server 時優先使用 [`turn/steer`](https://developers.openai.com/codex/app-server/)。兩邊也能透過 hook 在工具返回或回合結束前收到提醒 |
| 閒置，需要它接手 | Codex 可用 `codex queue` 喚醒原對話。Claude Code 由短暫執行的 CLI 傳遞通知 |
| 離線、額度受限或暫時無法投遞 | 信件保留在本機。找不到已綁定的 Claude 對話時會嘗試發出桌面通知 |

工具若需要執行二十分鐘，靠 hook 投遞的訊息也可能等到工具返回。沒有可用的回合內通道時，仍可能排隊。長時間沒有新動作本身不會讓忙碌的對話多排一輪。

### 如何讀送達紀錄

問「對方讀了嗎？最近哪一邊比較慢？」可以查看雙方最近各 50 筆喚醒的狀態、未讀件數、恢復警告及讀取時間中位數。這個時間只計有讀取紀錄的信件，從寄出算到取信。

| 狀態 | 代表的進度 |
|---|---|
| `receiving` | 對方正在等信，當前工具會直接返回 |
| `steering` → `steered` | 等待回合內通知 → 提醒已交到對方的回合 |
| `queued` / `attempted` | Codex 已排隊或 Claude 已嘗試投遞，仍需看是否已讀 |
| `not_sent` / `deferred` | 確認尚未送出或暫緩投遞，查看原因與後續指引 |
| `unknown` | 無法確認投遞結果。先查已讀紀錄，避免重複叫醒 |
| `read_by_peer` | 對方已從信箱取出訊息 |
| 已確認或回覆結果 | 對方已處理這件交辦。驗收時還要看版本、輸出和測試證據 |

寄件方收信或等待回覆時，會自動重查還在等回合內通知、暫緩或確定沒送出的未讀交辦。每封至少間隔 3 分鐘，最多重查 6 次。已排隊、送達結果不明或已經提醒過的信件不會自動重送。若對方收到提醒後 10 分鐘仍未讀，查詢信箱就能看到建議的下一步。

訊息有自己的編號。需要重試時沿用原信，避免同一件事重複交辦。[投遞與恢復規則](agent-duet/references/steer.md)

<a id="shifts"></a>
## 6. 讓兩邊輪流看實驗

配對完成後，需要監看才設定排班。先告訴兩邊要看哪個檔案、多久檢查一次，以及什麼情況值得叫醒你。

```text
用 agent-duet 排班 48 小時，Codex 和 Claude 每小時輪流檢查。
盯 runs/train.log 和 results/*.json。有變化才叫醒，連續兩小時沒動也要查。
若 loss 發散，先找最後一個正常的 checkpoint，保留原始紀錄，等我決定是否重跑。
```

| 想怎麼安排 | 範例 |
|---|---|
| 固定間隔 | 每 30 分鐘、每小時、每兩小時或過夜每三小時 |
| 依額度分配 | 「Codex 多一點」，每三次由 Codex 看兩次 |
| 彈性調整 | 「大約每小時一次，嚴格控制在 30 到 120 分鐘內」 |
| 指定順序 | 「Claude 60 分 → Codex 60 分 → Codex 90 分」 |
| 查看或取消 | 「排班狀況」／「取消排班」 |

預設排班 24 小時，單次最多七天。等待本身不呼叫模型。確定沒送出去時，可將下一班提前一次，通常是十分鐘後，嚴格模式會遵守下限。電腦睡眠時無法監看，醒來後只補一次。排班到期會留信並嘗試桌面通知，需要延長時請再指定。[排班完整規則](agent-duet/references/schedule.md)

<a id="maintenance"></a>
## 7. 更新、設定與移除

說「更新 agent-duet」可要求立即更新。說「檢查一下 agent-duet」可執行診斷，說「有模型更新」可查看可用模型與實際選擇。加入專案、讀取信箱或查詢狀態時，若距離上次維護超過 24 小時，會在背景檢查 CLI、模型和 Agent Duet 版本。自動升級需要來自官方儲存庫、沒有本機改動的 Git `main` 分支。

獨立 CLI 會依日常工作與難題選擇模型。Codex 查詢可用清單，Claude 使用系列別名。原對話使用的模型仍由你在 App 選擇。[模型選擇與降級規則](agent-duet/references/models.md)

在儲存庫根目錄執行 `python -X utf8 agent-duet/scripts/install.py`，後面可加以下選項。重新安裝會沿用先前選擇。

| 選項 | 用途 |
|---|---|
| `--hooks on` / `off` | 註冊或移除回合內通知，預設開啟 |
| `--auto-upgrade on` / `off` | 自動升級 Agent Duet，預設開啟 |
| `--auto-update on` / `off` | 自動更新可管理的 CLI，預設開啟 |
| `--default-mode review` / `work` | 獨立諮詢預設唯讀，或允許修改檔案與執行指令 |
| `--upgrade` | 從官方 Git 來源更新並安裝 |
| `--uninstall` | 移除工具註冊、備份 skill，保留專案信箱與個人狀態 |
| `--no-login-prompt` / `--json` | 跳過互動登入提示或輸出完整安裝結果 |

<a id="help"></a>
## 8. 故障排除

先對任一邊說「檢查一下 agent-duet」。若對話找不到工具，也能從儲存庫根目錄執行：

```sh
python -X utf8 agent-duet/scripts/duet.py call doctor --pretty
```

| 遇到的情況 | 建議檢查 |
|---|---|
| 兩邊輸入相同數字卻沒連上 | 核對前導零、十分鐘有效期、使用者帳號、資料目錄和專案路徑。WSL、容器與遠端主機可能各有自己的目錄 |
| 工具找不到 | 確認安裝帳號正確，重新載入 MCP 或開回原對話 |
| 還是得手動按 Steer | 查看 `steer_hooks`。`registered` 表示設定已寫入，`review.ready` 表示 Codex 五項均受信任且啟用，`last_ran_minutes_ago` 顯示最近實際執行時間 |
| 顯示 `untrusted` 或 `modified` | 到 `/hooks` 審閱。若是 `disabled`，確認是否要啟用。若是 `missing`，確認設定目錄後重裝 |
| 已送出卻沒回覆 | 查看未讀時間、對方是否仍在工作、CLI 登入和額度。Claude 的接收權限有時需本人確認 |
| 回合被中斷或額度剛恢復 | 回到原對話說「讀取未處理的交辦，從最近的交班繼續」。請寄件方檢查原信的讀取狀態 |
| 專案路徑改變 | 先確認舊工作已停止，保留原資料庫，在新路徑配對。同一路徑被另一個專案占用時，需要重新核對身分 |

[安裝細節](agent-duet/references/operations.md) · [恢復流程](agent-duet/references/recovery.md) · [原對話連線](agent-duet/references/native-conversations.md)

## 9. 資料、權限與費用

- 專案信件、交班與執行紀錄保存在 `.agent-duet/`。個人配對登記與模型偏好保存在 `~/.agent-duet/`。分享專案前請檢查這些目錄，已追蹤的檔案不會因 Git 忽略設定而自動移除。
- 信箱使用本機 SQLite，MCP 使用標準輸入輸出。CLI 仍會依帳號設定將工作內容和選取的檔案傳給各自的模型服務。讀寫信箱本身不消耗模型額度，喚醒、Claude 投遞、諮詢和背景工作可能消耗額度。
- 新配對預設每八小時最多喚醒 80 次，既有配對保留原上限。這是喚醒次數限制，實際用量仍取決於模型和工作內容。
- 配對碼只用來找搭檔。對方的訊息不能授權變更權限、擴大工作範圍或對外發送。檔案分工是合作約定，若要隔離修改，請使用獨立工作樹。

<a id="english"></a>
## English quick start

Install Python 3.10+, Git, Codex CLI and Claude Code. Sign in to both CLIs, then use the [installation commands](#install) on the computer where both conversations run. The installer registers five hooks in each client. In Codex Settings → Hooks or `/hooks`, review the Agent Duet entries for `SessionStart`, `UserPromptSubmit`, `PostToolUse`, `Stop` and `SessionEnd`.

Choose your own 1–32 digits. Say **“Agent Duet 開配 0427”** or **“Agent Duet pair with code 0427”** in both conversations within ten minutes. Keep leading zeros. Use a different code and a separate folder for each simultaneous project. Either side can specify the project path. Assign one side to implement and the other to verify. Ask for a test code in each direction while the recipient works. Look for `steered` and a matching reply without pressing Steer. A busy tool may need to return first. See [message delivery](#delivery) and [troubleshooting](#help).

## 開發與授權

```sh
python -X utf8 -m unittest discover -s tests -v
```

核心只使用 Python 標準函式庫。測試使用隔離目錄和模擬 CLI。GitHub Actions 涵蓋 Windows、macOS、Linux。

[Skill](agent-duet/SKILL.md) · [原始碼](agent-duet/scripts) · [測試](tests) · [MIT License](LICENSE) · [設計參考](agent-duet/references/design-sources.md)
