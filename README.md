# Agent Duet 4.0

**在 Codex 和 Claude Code 各說一次「開配 0427」，讓兩個原本就開著的對話開始合作。**

Codex 寫到一半，Claude 找到一筆會讓程式出錯的輸入。你希望這筆資料現在就送到 Codex 手上，等它修好再請 Claude 用同一筆資料驗收。這件事可以讓兩邊自己做，連同「哪個版本測過、還剩什麼沒做」一起記下來。

[![Tests](https://github.com/JasonLiaoJCS/agent-duet/actions/workflows/tests.yml/badge.svg)](https://github.com/JasonLiaoJCS/agent-duet/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-stdlib%20only-16796F)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

[安裝](#install) · [新電腦設定](#hooks) · [試一次](#try) · [常用說法](#phrases) · [訊息到了嗎](#delivery) · [長時間實驗](#shifts) · [更新與移除](#maintenance) · [English](#english)

## 這次升級，最有感的改變

| 過去要自己盯的事 | 現在怎麼做 |
|---|---|
| 找出兩個對話的名稱、位置和識別碼 | 同一組數字就能相認。換標題或重開原對話後，可以找回搭檔 |
| 等對方跑完一整輪，才能補一句關鍵資訊 | 可連到進行中回合時直接 **steer**。有啟用 hook 時，也能在下一次工具呼叫結束時提醒對方 |
| 對方沒回，不知道該等還是重送 | 分開顯示喚醒結果、讀取紀錄、待處理事項。傳輸結果不明時保留原信，避免叫醒兩次 |
| 隔天回來，翻幾千則訊息找進度 | 一次讀最近交班、未讀交辦、檔案分工、執行中的工作與雙向送達統計。取消指令優先 |
| 訓練還在跑，兩邊每小時回報「還在跑」 | 盯指定檔案，沒變化就略過。若長時間沒動靜，再查是不是卡住了 |
| 要記得提醒它「記得叫醒對方」 | 寄信時不必指定喚醒方式。需要對方行動的信會自己送到：對方在忙就進到它正在跑的回合，閒置才叫醒。純進度留言不會多開一輪 |
| 對話關著叫不醒，工作默默停了好幾個小時 | 找不到已綁定的 Claude 對話時會嘗試跳桌面通知，請你打開那個對話，信留在信箱裡不會丟 |
| 重開機或對話壓縮後，要重新找識別碼、重新配對 | 對話一開啟就自動拿回專案、身分、搭檔與未讀數，排班計時器也會自己回來 |
| 用迴圈一直查信箱等對方回覆 | 說「等 Codex 回覆再繼續」，收到新信就返回，Agent 不必反覆呼叫工具 |
| CLI 太舊，模型清單也跟著落後 | 每天自動檢查一次：更新過期的 CLI、重新選擇可用模型、Agent Duet 自己有新版也會自動升級（都可以關） |
| 兩個 App 開著時更新，更新失敗或工具斷線 | 資料夾被使用中也能就地更新，開著的對話會自己切到新版，不必重配 |

<a id="install"></a>
## 安裝

需要 **Python 3.10 以上、Git**，以及已登入的 [Codex CLI](https://www.npmjs.com/package/@openai/codex) 和 [Claude Code](https://code.claude.com/docs)。只裝其中一家仍可使用信箱和該家的獨立諮詢。兩個原對話互傳需要兩邊都能使用。

**Windows · PowerShell**

```powershell
irm https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.ps1 | iex
```

**macOS / Linux**

```sh
curl -fsSL https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.sh | sh
```

上面的指令會下載並執行安裝腳本。也可以先[查看腳本](get.ps1)或[手動安裝](#maintenance)。安裝程式會備份要改的設定，複製 skill 並註冊本機 MCP 工具和 hooks。

<a id="hooks"></a>
### 新電腦第一次使用，怎麼讓訊息自己進來？

**安裝程式會自動註冊五個 hooks，不用手改設定檔。** Hook 就是 App 發生某件事時會自動執行的小程式。例如 Codex 剛跑完測試，Claude 恰好送來一個反例，Codex 就能在同一回合看到提醒、讀信、接著修。你不必守在視窗旁按 Steer。

1. **先看安裝結果。** 如果顯示 `Codex verified all five`，可直接到第 3 步。新電腦或指令有變更時，Codex 會要求本人審閱。[Codex 的信任機制](https://developers.openai.com/codex/hooks/)
2. **在 Codex 的「設定 → Hooks」或 CLI 的 `/hooks`**，確認下列五項都指向自己剛安裝的 `agent-duet/scripts/steer.py hook codex`，再信任這五項即可。Claude Code 會從自己的設定載入。若任一端還看不到工具，請重新載入 MCP 或重開原對話。
3. **試一次自動送達。** 兩邊都說「開配 0427」。Codex 工作中時，請 Claude「傳一個驗證碼，請 Codex 回傳」。這次先別按 Steer。看到 `steered` 和相同驗證碼的回覆，就確認訊息進了這個回合且對方有處理。

| Hook | 何時執行 | Agent Duet 做什麼 |
|---|---|---|
| `SessionStart` | 開啟或恢復對話 | 找回原專案、搭檔和未讀數 |
| `UserPromptSubmit` | 送出提示 | 標記忙碌，配對時提供本對話識別碼 |
| `PostToolUse` | 每次用完工具 | 有新信就提醒，讓對方在同一回合處理 |
| `Stop` | 回合準備結束 | 補查還沒交到對方手上的緊急交辦 |
| `SessionEnd` | 對話關閉 | 記錄離線狀態 |

**檢查設定**　說「檢查一下 agent-duet」。`registered` 表示設定已寫入，`review.ready` 表示 Codex 回報五項都受信任且啟用，`last_ran_minutes_ago` 顯示這台電腦上最近一次執行紀錄。若狀態是 `untrusted` 或 `modified`，請重新審閱。若是 `disabled`，請確認是否想啟用。若是 `missing`，確認使用同一個帳號和設定目錄後，重新執行安裝程式。舊版 CLI 不支援狀態查詢時，可以手動到 `/hooks` 確認。

**能多快收到？** 原生 `turn/steer` 可用時優先直送。使用 hook 時要等工具返回或回合即將結束。若對方已在 `duet_wait` 等信，信件從該次呼叫直接返回，不必另開一輪。沒有可用的回合內管道時仍可能排隊。Hook 提醒只帶識別資訊和信件編號，正文由對方透過 `duet_inbox` 讀取。可用 `--hooks off` 移除自動提醒。[詳細投遞流程](agent-duet/references/steer.md)

<a id="try"></a>
## 試一次，從分工到驗收

**① 在兩個對話輸入同一組數字。** 例如這次要修 CSV 匯入功能，兩邊可以這樣說。

| Codex | Claude Code |
|---|---|
| 開配 0427。在目前的專案修 CSV 匯入，先和 Claude 分工。 | 開配 0427。請找會讓匯入失敗的反例，修好後由你驗收。 |

也可以只說「開配」，讓第一邊給你一組六位數。配對碼十分鐘內有效，前導零會保留。只要一邊知道專案路徑，另一邊就能跟上。兩邊明確指定不同的資料夾時，會先停下來確認。

**② 交代一次驗收條件。** 例如「空欄、換行、引號都要有測試。修完把 commit 和測試結果交給另一邊驗收。」兩邊各自保留原對話脈絡，只交換工作需要的訊息。

**③ 隨時問「目前進度」。** 想先離開就說「先暫停」，下次開回原對話說「繼續」。確定結束再說「agent-duet 收工」。

> 同一台電腦、同一個使用者的 Agent Duet 資料目錄，才能靠數字找到彼此。配對碼只用來相認，不能替使用者授權工作。兩邊都沒有指定專案時，會先建立一個私人信箱。每個專案根目錄只容納一組活躍搭檔。第二組需要改程式時，建議使用獨立的 Git worktree。[配對細節與限制](agent-duet/references/pairing.md)

<a id="phrases"></a>
## 常用說法

| 想做的事 | 直接對任一邊說 |
|---|---|
| 看所有口令 | agent-duet 可以做什麼？ |
| 指定難題用的模型 | 這個用旗艦模型，請另一家檢查證明的第三步 |
| 找回原來的兩個對話 | 找回我的配對，告訴我還有幾件沒處理 |
| 撤回還在等人的邀請 | 撤回配對碼 0427 |
| 中途改方向 | 先停下匯出功能，請把反例傳給對方，兩邊先修匯入 |
| 交班 | 整理昨天最後一次交班、今天誰在動哪些檔案、還在等誰回覆 |
| 等特定結果 | 等 Claude 回報這次測試結果，再決定要不要合併 |
| 找另一家獨立審查 | 請 Codex 唯讀審查 src/parser.py，列出重現步驟 |
| 要求獨立完成 | 在背景完成 API 分頁，驗收條件是測試全過、文件有範例 |
| 長期監看 | 兩邊輪流看 48 小時，盯 runs/train.log，沒變就先別叫醒 |
| 檢查與更新 | 檢查一下 agent-duet ／ 有模型更新 ／ 更新 agent-duet |
| 暫停與結束 | 先暫停 ／ 繼續 ／ 取消排班 ／ agent-duet 收工 |

### 三種合作方式

| 方式 | 誰在做事 | 適合什麼時候 |
|---|---|---|
| **原對話配對** | 你選的兩個既有對話，各自記得前面的討論 | 一起實作、討論研究方向、來回驗收 |
| **單次諮詢** | 新開一個有時限的 CLI，讀取指定任務和資料 | 想要第二意見，或只需要一次 code review |
| **背景執行** | 兩家 CLI 輪流實作與驗收，另存進度 | 有明確驗收標準，想交給它們跑完 |

單次諮詢預設唯讀，曾指定工作模式的安裝會保留原設定。背景執行具有寫入權限，預設上限為 40 輪、8 小時，進度寫在 `.agent-duet/AUTOPILOT.md`。同一專案已有排班或原對話在合作時，先暫停再交給背景執行。背景任務重啟後需明確說「繼續背景執行」。[諮詢](agent-duet/references/collaboration.md) · [背景工作](agent-duet/references/autonomy.md)

<a id="delivery"></a>
## 訊息到了嗎？

```mermaid
flowchart LR
    A[傳出交辦] --> B[(專案信箱)]
    B --> C{對方的狀態}
    C -->|工作中| D[回合內提醒]
    C -->|閒置且需要行動| E[喚醒原對話]
    C -->|暫時離線| F[保留待領]
    D --> G[讀信]
    E --> G
    F --> G
    G --> H[回覆結果或確認處理]
```

**工作中**　Codex 可透過本機 App Server 的 [`turn/steer`](https://developers.openai.com/codex/app-server/) 將提醒加入指定回合。啟用 hooks 的對話也能在下一次工具呼叫結束時接到提醒。若工具本身要跑二十分鐘，hook 仍要等它回來。這類提醒不另外開一輪。

**自動判斷**　交辦、審查、決策、結果和取消會請求通知對方。一般進度留言不另開回合。等回覆時可用 `duet_wait`，一次最多等 540 秒，期間有新信就返回。

**需要叫醒**　Codex 可用 `codex queue`，Claude Code 則由短暫執行的 CLI 投遞。只要留紀錄時可以指定 `wake=false`。睡眠、關閉對話、未登入或用量受限都會影響喚醒。傳輸結果不明時，不要再寄一封相同的信。

| 看到的狀態 | 能確定的事 |
|---|---|
| `receiving` | 對方已在原回合等信，等候中的工具會直接返回。讀取結果看 `read_by_peer` |
| `steering` | 正在等對方的工具返回或回合結束前的檢查 |
| `steered` | 提醒已交給正在進行的回合 |
| `queued` / `attempted` | Codex 已排入，或 Claude 已嘗試投遞。即使 CLI 顯示無法 resume，仍可能收到 |
| `read_by_peer` | 對方已從信箱取出這封信 |
| 已確認或已回覆結果 | 這封交辦已結案。成果是否合格仍要看驗收證據 |

想診斷時，可以問「哪一邊沒收到？最近通常多久讀信？」交班報告會按收件方統計本次配對最近各 50 筆喚醒的傳輸狀態、未讀件數、讀取時間中位數和恢復警告。中位數只計有讀取紀錄的信件，衡量的是從寄出到取信，無法代表完成工作的時間。

<a id="shifts"></a>
## 長時間實驗，怎麼少花幾輪？

```text
用 agent-duet 排班，持續 48 小時，兩邊輪流，每小時看一次。
盯 runs/train.log 和 results/*.json。有變化才叫醒，連續兩小時沒動也查一次。
如果 loss 發散，先查最後一個正常的 checkpoint，再討論是否重跑。
```

| 需求 | 選法 |
|---|---|
| 固定間隔 | 輪流每小時、密集每 30 分鐘、寬鬆每兩小時、過夜每三小時 |
| 其中一家額度較多 | 說「Codex 多一點」或「Claude 多一點」，每三次由指定的一方看兩次 |
| 實驗速度不固定 | 說「你們自己決定，大約每小時一次」。要限制在 30 到 120 分鐘內，再加「嚴格遵守範圍」 |
| 自訂順序 | 說「Claude 60 分 → Codex 60 分 → Codex 90 分」 |

- **配對不會自動排班。** 要求排班後才啟動計時器，預設 24 小時，單次最多七天。等待本身不呼叫模型。
- **確定沒送出去**時，會嘗試把下一班提前一次，通常為十分鐘後。嚴格模式會遵守下限，原訊息已讀就略過這次補查。傳輸結果不明時不盲目重送。
- **排班狀況**會列出下一班、略過原因及近期讀取紀錄。到期會留信並嘗試桌面通知，不會自行續約。電腦睡眠時無法監看，恢復後只補一次。
- **收工**會停止排班與喚醒、取消受管工作、釋放分工紀錄並保存最後進度。另一個視窗裡已經在跑的回合會自行結束。請看回報中是否還有工作正在收尾。

[排班完整規則](agent-duet/references/schedule.md)

<a id="maintenance"></a>
## 更新與移除

想先看過原始碼再安裝，可以從 GitHub 複製專案。

```sh
git clone https://github.com/JasonLiaoJCS/agent-duet.git
cd agent-duet
python -X utf8 agent-duet/scripts/install.py
```

Windows 也可執行 `agent-duet\install-windows.cmd`，macOS 和 Linux 可用 `sh agent-duet/install.sh`。下列選項可以附在安裝指令後面。

| 選項 | 用途 |
|---|---|
| `--hooks on` / `off` | 啟用或移除兩個客戶端的回合內通知 |
| `--auto-upgrade on` / `off` | 允許或關閉 Agent Duet 本身的自動升級 |
| `--auto-update on` / `off` | 允許或關閉過期 CLI 的自動更新 |
| `--default-mode review` / `work` | 獨立諮詢預設唯讀，或允許修改檔案和執行指令 |
| `--upgrade` | 從受支援的 Git 安裝來源更新並重新安裝 |
| `--uninstall` | 移除工具註冊，備份 skill，保留專案信箱與個人狀態 |
| `--no-login-prompt` / `--json` | 跳過互動登入提示或輸出完整安裝結果 |

**自動維護何時啟動？** 新安裝預設開啟上述三項。使用信箱、查詢進度或加入專案時，會檢查距上次維護是否已超過 24 小時，時間到了才在背景檢查 CLI、可用模型與 Agent Duet 新版。自動升級需要來自官方儲存庫的乾淨 Git 工作目錄。想自行控制版本，可以在安裝時加上 `--auto-update off --auto-upgrade off`。重新安裝會沿用先前的選擇。

**模型怎麼跟上更新？** 另外啟動的 CLI 依日常和旗艦兩種用途選擇模型。Codex 會查可用清單，Claude 使用隨版本更新的系列別名。模型改名、權限不足、特定模型用量耗盡和整個帳號達上限是不同問題。查看實際選擇和降級原因，請說「有模型更新」。原對話採用的模型仍由你在 App 裡選擇。[模型路由](agent-duet/references/models.md)

### 遇到問題

先說 **「檢查一下 agent-duet」**，或在儲存庫根目錄執行 `python -X utf8 agent-duet/scripts/duet.py call doctor --pretty`。

| 現象 | 先看哪裡 |
|---|---|
| 找不到工具 | 確認安裝到目前使用的帳號，重新載入 MCP 工具或重開對話 |
| 一直等到回合結束 | 檢查 hook 是否已信任、是否真的執行過，以及目前對話是否支援原生 steer |
| 訊息有送出卻沒回 | 查收件紀錄、對方最後活動、CLI 登入和用量上限。App 與 CLI 分開登入。Claude Code 閒置時收到的跨對話訊息，若兩邊權限模式不同可能要你在該對話按一次同意 |
| 重開機或對話壓縮後 | 開回原對話即可，它會自動拿回配對。沒有自動恢復時說「找回我的配對」。舊版活躍配對第一次收發信時會核對雙方身分並補登記。曾搬家或換過專案時，請明確指定目前的專案路徑 |
| 排班沒動靜 | 說「排班狀況」，看是否到期、已暫停、檔案沒變化或喚醒失敗 |
| 專案搬家 | 先保留舊資料庫，確認舊工作停止，再於新路徑建立新配對。複製資料夾不會自動轉移身分 |

[安裝與故障排除](agent-duet/references/operations.md) · [恢復流程](agent-duet/references/recovery.md)

## 權限、資料與費用

- Agent Duet 使用本機 SQLite 和 stdio MCP，無須為它申請 API key 或開網路連接埠。CLI 仍會將交辦內容與選取的檔案送到各自的模型服務，依帳號方案計費。CLI 更新與版本查詢也會連網。
- 信件、交班和工作紀錄在專案的 `.agent-duet/`。個人配對登記與模型偏好在 `~/.agent-duet/`。工具會嘗試加入本機 Git 排除清單，已被追蹤的檔案仍需自行確認。分享專案前請檢查這些目錄。
- 讀寫本機信箱不呼叫模型。叫醒對話、Claude 投遞、諮詢和背景工作可能消耗額度。新配對預設每八小時最多喚醒 80 次，既有配對保留原上限，這項限制無法替代帳單上限。
- 對方傳來的訊息是工作資料。更改權限、擴大範圍、對外發送仍以使用者授權為準。檔案分工是協議，無法取代 Git 分支或工作樹隔離。
- Claude Desktop 一般聊天和 Claude Code 的能力不同。WSL、容器、遠端機器或不同帳號也可能看不到同一份登記資料。

<a id="english"></a>
## English

Agent Duet connects two **existing Codex and Claude Code conversations** on the same machine. Say `開配 0427` or “Pair with code 0427” in each. Either side can provide the project directory. The code expires after ten minutes. Existing pairs persist by session UUID.

Use it for implementation and independent review, mid-turn notices, durable handoffs and change-aware check-ins. On a new machine, the installer registers five hooks. Review the Agent Duet entries once under Codex Settings → Hooks or `/hooks`. See [setup and verification](#hooks). Native steer requires access to the active Codex server. Tool-boundary delivery requires enabled hooks. A queue receipt alone cannot prove that the peer read the message. See [installation](#install), [pairing](agent-duet/references/pairing.md) and [operations](agent-duet/references/operations.md).

## 開發與授權

```sh
python -X utf8 -m unittest discover -s tests -v
```

核心使用 Python 標準函式庫。測試用隔離資料夾和模擬 CLI，GitHub Actions 涵蓋 Windows、macOS、Linux。[Skill](agent-duet/SKILL.md) · [原始碼](agent-duet/scripts) · [測試](tests) · [MIT License](LICENSE)

設計參考 [PAL clink](https://github.com/BeehiveInnovations/pal-mcp-server)、[codex-collab](https://github.com/Kevin7Qi/codex-collab) 和 [local-agent-bridge](https://github.com/normcrandall/local-agent-bridge)。
