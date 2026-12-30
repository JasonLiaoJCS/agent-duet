# Agent Duet 4.0.2

**讓 Codex 和 Claude Code 在同一個專案裡一起工作。**

用的就是你已經開著的兩個對話。你可以請 Codex 寫程式，請 Claude Code 檢查。Claude 找到問題會直接交回 Codex 修，修完再驗一次。你不用夾在中間複製貼上。

[![Tests](https://github.com/JasonLiaoJCS/agent-duet/actions/workflows/tests.yml/badge.svg)](https://github.com/JasonLiaoJCS/agent-duet/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-stdlib%20only-16796F)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

[第一次使用](#start) · [口令表](#phrases) · [怎麼分工](#teamwork) · [排班](#shifts) · [遇到問題](#help) · [更新與移除](#maintenance) · [English](#english)

## 為什麼需要它

如果你同時用 Codex 和 Claude Code，可能常把一邊的答案貼到另一邊，問「你覺得呢？」再把建議貼回去，解釋哪些方法已經試過、哪些決定不能改。來回幾次，兩邊看的可能已經是不同版本。

舉例來說，你和 Claude 討論過 CSV 匯入的規則，決定空欄要保留，`"Taipei, Taiwan"` 裡的逗號也不能把地名拆成兩欄。現在 Codex 寫好了，最適合驗收的就是當時跟你討論過規格的 Claude。新開的對話即使看得到程式，也未必知道這些約定。

Agent Duet 把這兩個對話配成一組。**各自的討論留在原處，雙方透過專案信箱交換工作需要的資訊。** 你可以讓一邊實作、一邊驗收，也可以請兩邊先各提方案，討論過再交給你決定。

## 它能做什麼

- **一句話配對。** 自己選一組數字，在兩個對話各說一次「Agent Duet 開配 0427」，就能讓它們找到彼此。
- **分工、交接、互相檢查。** 一邊把改動和測試結果交給另一邊。用 Git 的專案還會附上版本資訊，讓搭檔知道該檢查哪一版。
- **工作中也收得到消息。** 例如 Claude 找到反例時，Codex 可以在測試跑完的那一刻收到提醒，接著在同一輪處理。若它正閒著，工具會嘗試叫醒原對話。
- **查得到誰在等誰。** 隨時問「他收到了嗎？」就能分清楚信寄出了、對方讀過了，還是已經回報結果。
- **隔天接著做。** 信箱、分工與交班紀錄留在本機。重開原對話後可以找回搭檔，不必再配一次。
- **只請另一家幫一次忙。** 不用配對，也能請另一家獨立審查一段程式或一份文件。
- **長任務交給兩邊輪班。** 例如讓兩邊每小時輪流看一次進度，或等指定檔案有變化才叫醒搭檔。
- **交給背景執行。** 給兩邊明確的任務和驗收標準，讓它們在背景輪流實作和審查。
- **自動維護。** 使用時定期檢查可用模型、命令列工具和 Agent Duet 本身，能自動更新的就替你更新。
- **一句話收工。** 說「agent-duet 收工」，讓它結束排班、停止互相喚醒，並列出哪些工作還在收尾。

<a id="start"></a>
<a id="install"></a>

## 三分鐘上手

第一次使用，先在**終端機**安裝。裝好以後，配對、交辦、查進度和收工都直接在**對話框**裡說。

### 1. 安裝一次

請在同一台電腦、同一個使用者帳號下準備好 [Python](https://www.python.org/downloads/) 3.10 以上（建議 3.11 以上）、[Git](https://git-scm.com/downloads)、[Codex CLI](https://developers.openai.com/codex/cli/) 和 [Claude Code](https://code.claude.com/docs/en/quickstart)（原對話喚醒需要 2.1.234 以上）。CLI 就是能在終端機執行的版本。即使用桌面 App，Agent Duet 也會用到它們來聯絡對方。

依作業系統選一行執行。指令會下載並執行安裝腳本，想先看內容可以打開 [get.ps1](get.ps1) 或 [get.sh](get.sh)。

**Windows · PowerShell**

```powershell
irm https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.ps1 | iex
```

**macOS、Linux · 終端機**

```sh
curl -fsSL https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.sh | sh
```

安裝程式會備份要修改的設定、把工具裝到兩邊，並檢查登入狀態。看到 `SIGNED OUT` 就照提示登入。桌面 App 和 CLI 的登入狀態可能不同。

### 2. 重新開啟 Codex 和 Claude Code

第一次安裝後，把兩邊重新開啟一次，讓它們載入新工具。你可以繼續用原本的對話。請選 **Claude Code**，一般的 Claude 聊天視窗無法接收這種喚醒。

<a id="hooks"></a>

### 3. 在 Codex 確認自動收信設定

Hook 是 App 在特定時機自動執行的小程式。例如，Codex 跑測試時 Claude 傳來一個反例，測試一結束，hook 就能提醒 Codex 在這一輪讀信。你不用手動把訊息送進去。

如果安裝結果顯示 `Codex verified all five`，直接到第 4 步。若安裝程式提示你審閱，請在 Codex 做一次以下設定。

1. 桌面版開啟「設定 → Hooks」，或在 Codex CLI 輸入 `/hooks`。
2. 找到 Agent Duet 的五項事件，確認指令指向本機安裝的 `agent-duet/scripts/steer.py hook codex`。
3. 逐項審閱，對確認過的項目按「信任」。Claude Code 端由安裝程式設定。

[五項事件](#hook-details)分別是 `SessionStart`、`UserPromptSubmit`、`PostToolUse`、`Stop` 和 `SessionEnd`。跳過信任仍能用信箱，但 Codex 忙碌時可能要等這一輪結束才看到新信。

<a id="try"></a>

### 4. 在兩個對話各說一次

在同一個專案裡開啟你想配對的 Codex 和 Claude Code 對話。**自己選一組數字**，例如 `0427`，在兩邊各貼一次完全相同的口令。先貼哪一邊都行。

```text
Agent Duet 開配 0427
```

先貼的那一邊可能會說「等待配對」。不用等它回完，**在十分鐘內去另一邊貼上同一句話**。兩邊會互傳測試訊息。確認它們說的是同一個專案、搭檔正確，而且雙方都收到回覆，就配好了。

> 如果對話沒有開在專案資料夾裡，在其中一邊加上實際路徑，例如「Agent Duet 開配 0427，專案在 D:\demo」。兩邊都不知道專案在哪裡時，會先開一個私人信箱。你仍然可以試下一步。之後要把紀錄存進實際專案，請在該資料夾用新碼配對，原信箱會留在本機。

### 5. 配好以後，只要對一邊交代任務

想先試試看？把下面這段貼到 **Codex**。這個例子只討論需求，任何專案都可以試。

```text
我們要做一個 CSV 匯入功能。請你先列出兩個容易出錯的例子，
傳給剛配對的 Claude，請它再補一個你沒想到的例子。
等它回覆後，把三個例子的輸入、預期結果和提出者整理成一張表。
這次只討論，先不要改檔案。
```

你應該能在 Claude 的原對話看到它接手，再回到 Codex 看到整理好的表。**不用把 Claude 的回答貼回去。**

下面是我們用兩個對話實際試過的一組結果。你的例子可能不同，重點是表裡有雙方各自提出的內容。

| 提出者 | CSV 輸入 | 預期結果 |
|---|---|---|
| Codex | `A,,C` | 三欄，第二欄保留為空 |
| Codex | `"Taipei, Taiwan",TW` | 兩欄，第一欄是完整的 `Taipei, Taiwan` |
| Claude Code | `1,"first line`<br>`second line"` | 一筆資料、兩欄，第二欄包含一個換行 |

如果只有一邊在說話，先問「另一邊讀到哪一封？它回了什麼？」或看[遇到問題](#help)。

## 整個流程

```mermaid
flowchart LR
    A[配對兩個對話] --> B[交代任務]
    B --> C[分工實作]
    C --> D{搭檔驗收}
    D -->|發現問題| C
    D -->|通過| E[回報結果]
```

安裝和首次信任只做一次。每個專案各配一次，隔天開回原對話就能繼續。中途可以問「目前進度」，要定時檢查才需要排班。確認成果後，說「agent-duet 收工」。

<a id="phrases"></a>

## 口令表

下面的句子直接對 Codex 或 Claude Code 說。除了配對時兩邊要用同一組碼，其餘通常只要對一邊說，用自己的話也可以。

| 你想做的事 | 你可以這樣說 | 會發生什麼 |
|---|---|---|
| 配對兩個對話 | Agent Duet 開配 0427 | 兩邊用你選的數字找到彼此 |
| 請它選碼 | Agent Duet 開配 | 產生六位數字，給你一句能直接貼到另一邊的口令 |
| 取消還在等人的邀請 | 撤回配對碼 0427 | 從最先登記的對話撤回這組碼 |
| 用路徑配對 | 用 agent-duet 配對這個專案，路徑是〈完整路徑〉，目標是〈要完成的事〉 | 給你一句可以貼到另一邊的話 |
| 找回搭檔 | 找回我的配對 | 列出這個對話配過的專案、搭檔和未讀信件 |
| 指定分工 | 這次由 Claude 主導，Codex 負責審查 | 雙方確認誰改哪些檔案、誰來驗收 |
| 等對方看過再做 | 等 Claude 回覆再繼續 | 收到回信後再往下做。一次最多等 9 分鐘 |
| 查是否送到 | 他收到了嗎？ | 查對方是否已讀、回覆，或卡在投遞 |
| 查進度 | 目前進度？還差哪些測試？ | 彙整兩邊已完成的事、目前分工和待驗收項目 |
| 改方向 | 目標改成只修匯入，先不做匯出 | 兩邊對過新的範圍，更新共同目標 |
| 請另一家獨立看一次 | 用 agent-duet 請 Claude 唯讀審查這份設計 | 另外開一個短期工作，完成後把意見帶回來 |
| 指定模型 | 這個用旗艦模型，請另一家檢查推導 | 這次獨立諮詢優先用旗艦模型 |
| 設定輪班 | 用 agent-duet 排班，每小時輪流看一次 | 建立一份兩邊共用的班表 |
| 看班表或停掉班表 | 排班狀況／取消排班 | 查看下一班，或只取消定時檢查 |
| 交給背景執行 | 用 agent-duet 在背景完成分頁功能，驗收標準是測試全過 | 由獨立的背景工作輪流實作、測試和審查 |
| 暫停 | 先暫停，記下下次從哪裡接 | 保存進度，暫停喚醒和排班，停止受管理的工作 |
| 隔天接著做 | 繼續，先讀昨天的交班紀錄 | 找回進度，確認搭檔與先前暫停的班表 |
| 檢查環境 | 檢查一下 agent-duet | 檢查安裝、登入和收信設定，嘗試修復問題 |
| 登入後重試 | 登入好了 | 重試先前因登出而沒做成的步驟 |
| 查看可用模型 | 有模型更新 | 重新查詢模型和 CLI 版本 |
| 更新工具 | 更新 agent-duet | 從官方儲存庫更新並重新安裝 |
| 結束合作 | agent-duet 收工 | 結束排班和喚醒，存下成果，列出仍在收尾的工作 |
| 忘了口令 | agent-duet 可以做什麼？ | 在對話裡列出常用說法 |

<a id="teamwork"></a>

## 不同的工作，怎麼交代

### 讓原來的兩個對話一起做

配對後，把**要做什麼、誰來做、怎樣才算完成**講清楚。接著前面的例子，如果專案已經有 CSV 匯入功能，可以這樣說。

```text
請 Codex 把剛才整理的三個例子寫成測試，修正沒通過的部分。
請 Claude 用同一版程式重跑測試，再找一個能讓它出錯的輸入。
如果找到問題，直接交回 Codex 修。最後告訴我改了哪些檔案、
實際跑過哪些測試，還有哪些情況沒驗證。先不要發布。
```

在 Git 專案裡，回報成果時預設會附上分支、commit 和還沒提交的檔案，方便搭檔確認自己看的是哪一版。兩邊也能先約好各自負責哪些檔案。這是分工約定，檔案本身仍然可以被修改。

**也可以一起讀文件。** 例如「請 Claude 讀這份規格，列出三個容易有不同解讀的地方。請 Codex 對照現有實作，標出哪些地方真的有差異。最後把需要我決定的問題整理給我。」

### 只想多聽一個意見

這種用法不用先配對。想讓 Codex 另外看一眼，可以把下面這段貼到 Claude Code，把檔名換成自己的。

```text
用 agent-duet 另開一次 Codex 唯讀審查，看看 src/parser.py 遇到空欄會怎樣。
請給我能重現問題的最小輸入，先不要改程式。
```

這會另外開一個 Codex 命令列工作，完成後把結果交回來。它看得到你指定的資料和專案檔案，沒有你原本 Codex 對話的討論紀錄。如果要它沿用之前的討論，就說「請剛才配對的 Codex 看」。

### 想同時做幾個專案

每一對對話用不同的數字，分別在自己的專案資料夾配對。數字由你選，限 **1 到 32 位半形數字**，`0427` 和 `427` 是不同的碼。十分鐘是加入邀請的期限，成功配對後不會因為時間到了就斷線。

同一個專案資料夾同時只接受一組搭檔。想讓兩組人馬各改一個版本，可以把兩份程式放在不同資料夾，或使用 Git worktree。已經知道完整路徑和目標時，也可以用原本的長句配對，照著第一邊回覆的文字貼到另一邊。

```text
用 agent-duet 配對這個專案，路徑是 /path/to/project。
目標是讓匯入功能保留空欄，並補上回歸測試。
```

把路徑換成實際的專案位置。[配對、換對話和撤回邀請](agent-duet/references/pairing.md)

<a id="delivery"></a>

### 對方現在很忙，還收得到嗎？

寄給對方的內容先放在專案信箱。接下來怎麼提醒它，取決於它正在做什麼。

| 對方的狀況 | 訊息怎麼送 |
|---|---|
| 正在等你的回覆 | 信件直接交給正在等信的對話 |
| 正在工作 | 優先在這一輪提醒它。若它正在執行一個很久才會結束的指令，可能要等指令跑完 |
| 閒著，輪到它驗收 | 嘗試叫醒原對話接手 |
| 閒著，只是收到進度更新 | 留在信箱，等它下次工作時再看，省下一輪用量 |
| 對話關著、電腦睡了或額度用完 | 信件會留著。等環境恢復，打開原對話說「讀取未處理的交辦，從上次的進度繼續」 |

**想知道對方有沒有接手，就問「它讀到了嗎？回了什麼？」** 已收到提醒、已讀取信件和已經驗收，是三件不同的事。暫時沒送出的交辦，寄件方下次收信或等待回覆時會再檢查。先查原信，可以避免同一件工作交辦兩遍。

<a id="shifts"></a>

### 工作要跑一整晚，讓兩邊排班

如果工作已經在跑，只需要有人定時看進度，就把這段貼到其中一邊。

```text
用 agent-duet 排班，接下來 8 小時每小時輪流檢查一次。
盯著 logs/build.log，有變化才叫醒，連續兩小時沒動也要查。
如果失敗，保留第一個錯誤和相關紀錄，先不要自動重跑。
```

把檔名換成專案裡實際的紀錄檔。你可以在同一句話調整班表。

| 你說 | 怎麼安排 |
|---|---|
| 輪流 | 每小時換一邊檢查 |
| Codex 多一點／Claude 多一點 | 每三次讓指定的一邊負責兩次 |
| 密集／寬鬆／過夜 | 分別每 30 分鐘、2 小時、3 小時換一邊 |
| 每 45 分鐘輪流 | 用你指定的間隔 |
| Claude 60 分 → Codex 60 分 → Codex 90 分 | 依指定的順序和間隔循環 |
| 你們自己決定，大約每小時一次 | 每次看完決定下次誰看、多久後再看。加上「嚴格限制」可把間隔限定在 30 到 120 分鐘 |

配對本身不會啟動排班。要求排班卻沒指定多久時，預設持續 24 小時，單次最長 7 天。電腦睡眠期間沒辦法檢查，醒來後只補一次。輪班中間有急事，兩邊仍能直接聯絡。[排班細節](agent-duet/references/schedule.md)

### 想讓兩邊在背景把任務做完

要讓兩邊自行實作、測試和審查，可以指定一個明確的終點。

```text
用 agent-duet 在背景完成 API 分頁。
驗收標準是第一頁、最後一頁和空結果都有測試，全部通過，
而且文件裡要有一個能執行的範例。完成後停止，不要部署。
```

這會另外啟動兩家的命令列工作，輪流接手。**背景執行可以改檔和執行指令，會略過一般的逐步核准。** 請只在信任、且能復原改動的專案使用。同一專案若已由原對話合作或排班，先暫停再切換。

預設最多 40 輪或 8 小時，進度寫在 `.agent-duet/AUTOPILOT.md`。你可以問「背景工作目前進度？」確認是驗收通過、需要你決定，還是遇到限制而停止。執行期間電腦要保持開機、連線且不要睡眠。[背景執行細節](agent-duet/references/autonomy.md)

### 今天先停，或整個專案收工

- **「先暫停」** 會暫停排班和互相喚醒，停止這個專案由 Agent Duet 管理的諮詢與背景工作。想留下詳細交班，可以再說「記下測過哪一版、卡在哪裡、下一步做什麼」。
- **「繼續」** 讓原對話讀取交班紀錄並恢復合作。要接回獨立的背景任務，請明說「繼續背景執行」。
- **「agent-duet 收工」** 會結束班表、停止喚醒、取消受管理的工作、釋放檔案分工，列出已停止和仍在收尾的項目。信箱與紀錄會保留。

對方已開始的回合可能還在執行。你自己另開的程式，例如正在跑的建置或訓練，也不會因為取消排班就停止。

## 哪些事情需要你動手

| 事情 | 你要做什麼 | Agent Duet 會幫你做什麼 |
|---|---|---|
| 第一次安裝 | 執行安裝指令，重新開啟兩邊 | 備份設定、註冊工具、檢查登入 |
| 啟用自動收信 | 在 Codex 審閱並信任指定的 hooks | 寫好設定，列出還沒啟用的項目 |
| 選擇搭檔 | 在兩個對話貼相同的口令 | 找到對方，互傳訊息確認連線 |
| 登入失效 | 在瀏覽器完成登入 | 偵測登出，嘗試開啟登入視窗 |
| 對話已關閉 | 重新打開原對話 | 保留信件和交班紀錄。找不到要喚醒的 Claude Code 對話時，嘗試發出桌面通知 |
| 選模型 | 在 App 選原對話的模型 | 為另開的工作選擇可用模型 |
| 決定工作範圍 | 說明哪些可以改、怎樣算完成 | 安排分工、交換結果並依條件驗收 |

## 預設值、權限與費用

| 項目 | 全新安裝時的設定 |
|---|---|
| 排班、背景執行 | 都不會自動開始 |
| 另外請一家審查 | 預設唯讀（`review`）。曾改過設定的安裝會沿用先前的選擇 |
| 背景完成任務 | 工作模式（`work`），可改檔、執行指令 |
| 模型 | 獨立工作通常使用日常模型，難題可指定旗艦 |
| 自動更新 | CLI 和 Agent Duet 都預設開啟，可分別關閉 |
| 自動喚醒 | 新配對預設每 8 小時最多 80 次。工作中的回合內提醒不計入，舊配對沿用原上限 |

**模型怎麼選？** 一般開發、整理和審查用日常模型。遇到反覆修不好的錯誤或需要仔細推導的問題，可以說「這個用旗艦模型」。想知道自己帳號能用哪一款，可以問「日常和旗艦各會用哪個模型？這次實際用了哪個？」

獨立工作會查詢 Codex 可用的模型，Claude Code 則使用模型系列名稱。指定的模型不在方案內或暫時無法使用時，工具會嘗試可用的替代選項，並回報實際選擇。原對話被叫醒時仍使用你在 App 選的模型。[模型選擇規則](agent-duet/references/models.md)

**哪些會消耗額度？** Agent Duet 本身免費，不需要另外申請它的 API 金鑰。存信、讀取本機紀錄和等待本身不呼叫模型。對話繼續工作、叫醒搭檔、請另一家審查、透過 Claude 傳遞通知或在背景執行，都可能消耗你帳號的額度。喚醒次數上限無法限制實際費用。

**資料放在哪裡？** 專案信箱與進度在 `.agent-duet/`，配對登記與模型偏好在 `~/.agent-duet/`。Agent Duet 會嘗試將專案信箱加入本機 Git 排除清單。分享資料夾前請檢查內容，已經被 Git 追蹤的檔案不會自動移除。兩家 CLI 仍會把工作需要的提示和檔案內容送往各自的模型服務。配對碼只用來找搭檔，對方傳來的訊息不能替你授權。

<a id="help"></a>

## 遇到問題

先在對話裡說 **「檢查一下 agent-duet」**。它會檢查工具、登入與通知設定，能修復的會先處理，再告訴你還缺哪一步。

| 狀況 | 可以怎麼做 |
|---|---|
| 裝完後，對話不知道 Agent Duet 是什麼 | 重新開啟兩邊，或重新載入 MCP 工具。若仍找不到工具，用下方的終端機指令檢查 |
| 能用桌面 App，卻說還沒登入 | 在終端機執行 `codex login` 或 `claude auth login`，完成瀏覽器登入後說「登入好了」 |
| 找不到 CLI | 在終端機試 `codex --version` 和 `claude --version`。若裝在特殊位置，可用 `AGENT_DUET_CODEX_BIN`、`AGENT_DUET_CLAUDE_BIN` 指定執行檔 |
| 同一組數字沒配上 | 檢查前導零、十分鐘期限和兩邊指定的資料夾。兩邊都要能讀到同一使用者的本機資料目錄 |
| 顯示這個專案已有人配對 | 回原對話說「找回我的配對」。新開同名視窗仍是另一個對話 |
| 工作中仍要手動按 Steer | 請它「檢查兩邊的 hooks 有沒有實際執行」。在 Codex 的 `/hooks` 檢查信任與啟用狀態，長時間執行的工具也可能還沒返回 |
| 寄出後一直沒回覆 | 問「對方已讀了嗎？目前還在工作嗎？」檢查原對話、登入、額度與喚醒上限。 |
| 電腦重開、對話中斷或額度剛恢復 | 打開原對話說「繼續，先讀未處理的訊息和上次交班」。再問「排班狀況」確認是否需要恢復 |
| 班表好像沒在跑 | 問「排班狀況」，檢查是否已到期、暫停，或因檔案沒變化而跳過 |
| 已達喚醒上限 | 信還在信箱。可請接手的那一邊直接讀信，不必重寄 |
| 回報改用了另一個模型 | 問「為什麼換模型？」核對目前的方案、可用額度和 CLI 版本 |
| 專案搬家後出現路徑不符 | 先停掉原位置的合作、備份信箱，再依[恢復說明](agent-duet/references/recovery.md)確認新路徑。不要直接覆蓋舊資料庫 |
| 只有一家的 CLI | 可以用信箱、紀錄與已安裝那一家的獨立諮詢。兩個原對話互相叫醒需要兩家都裝好 |

如果對話完全找不到工具，可以在 Agent Duet 儲存庫根目錄執行下面的診斷指令。

```sh
python -X utf8 agent-duet/scripts/duet.py call doctor --pretty
```

一鍵安裝預設把儲存庫放在家目錄的 `agent-duet` 資料夾。系統使用 `python3` 時，將指令中的 `python` 換成 `python3`。

## 它是怎麼運作的

兩個對話透過本機工具讀寫同一個 SQLite 信箱。通知只提醒對方有信，實際內容由收件方打開信箱讀取。

```mermaid
flowchart LR
    A[Codex 原對話] -->|寫信| M[(本機專案信箱)]
    M -->|讀信| A
    B[Claude Code 原對話] -->|寫信| M
    M -->|讀信| B
```

想知道提醒怎麼出現、某封信送到了哪一步，可以展開下面兩段。

<a id="hook-details"></a>

<details>
<summary>五個 hooks 各做什麼？</summary>

| 事件 | 作用 |
|---|---|
| `SessionStart` | 開啟或恢復對話時找回搭檔和待處理的信件 |
| `UserPromptSubmit` | 送出提示時標記正在工作，配對時提供目前對話的識別碼 |
| `PostToolUse` | 工具執行完檢查新信，讓對話能在同一輪處理 |
| `Stop` | 準備結束這一輪時，補查還沒提醒過的交辦 |
| `SessionEnd` | 關閉對話時記錄離線狀態 |

安裝程式會自動登記。搬到新電腦或指令內容變更後，Codex 可能要求你再審閱一次。[Codex hooks 官方說明](https://developers.openai.com/codex/hooks/)

如果你的 Codex 支援 `Interrupt`，還能選擇在手動中斷時把對話標成閒置。先完成五項基本設定，再從儲存庫根目錄執行下列指令，並到 Codex 審閱新增的項目。

```sh
python -X utf8 agent-duet/scripts/steer.py interrupt on
```

把 `on` 改成 `off` 就能單獨移除。斷電或額度用完時，App 未必會發出中斷事件。

</details>

<details>
<summary>送達紀錄裡的英文代表什麼？</summary>

| 紀錄 | 意思 |
|---|---|
| `receiving` | 對方正在等信，訊息會由等待中的工具返回 |
| `steering` → `steered` | 等待送入目前回合 → 提醒已進入回合 |
| `queued` / `attempted` | Codex 已排隊，或已嘗試透過 Claude 傳遞。還需要查對方是否已讀 |
| `not_sent` / `deferred` | 確定尚未送出或暫緩投遞 |
| `unknown` | 無法判斷投遞結果，請先查原信，避免重複喚醒 |
| `read_by_peer` | 對方已從信箱取信。是否完成工作還要看回覆和驗收結果 |

Codex 能連到目前的 App Server 時，優先使用 [`turn/steer`](https://developers.openai.com/codex/app-server/)。兩邊也能透過 hooks 收信。要喚醒閒置的 Codex 時可使用 `codex queue`，Claude Code 則透過短暫執行的 CLI 傳遞通知。

寄件方收信或等待時，會重查還在等回合內通知、暫緩或確定沒送出的未讀交辦。每封至少間隔 3 分鐘，最多重查 6 次。已排隊、結果不明或已經提醒過的信件不會自動重送。[投遞與恢復規則](agent-duet/references/steer.md)

</details>

## 目前的限制

- 互相喚醒需要 Codex 和 Claude Code。一般的 Claude 聊天視窗無法取代 Claude Code。
- 兩邊要能存取同一台電腦上的資料。WSL、容器、虛擬機或遠端主機可能各自使用不同的家目錄。
- 關閉對話、失去連線、電腦睡眠、額度用盡，或沒有可用的回合內通知途徑時，訊息可能延後送達或排隊。
- 每個專案資料夾只能有一組活躍搭檔。分工不會鎖住檔案，兩邊同時修改同一段程式仍可能衝突。
- 背景執行不會在重開機後自行恢復。要接續未完成的任務，請說「繼續背景執行」。
- 信箱能保留訊息，無法保證對方已經照做。需要驗收時，請它附上測試結果、檔案或可以重現的步驟。

<a id="maintenance"></a>

## 安裝選項、更新與移除

日常使用直接說 **「更新 agent-duet」**。工具在使用時約每 24 小時檢查一次版本。自動升級需要從官方儲存庫取得、沒有本機修改的 Git `main` 分支。重新安裝會保留原本的配對、信箱和設定偏好。

想手動安裝，請在終端機依序執行下面三行。

```sh
git clone https://github.com/JasonLiaoJCS/agent-duet.git
cd agent-duet
python -X utf8 agent-duet/scripts/install.py
```

在最後一行後面加上需要的選項。已經裝過的人可以直接在儲存庫根目錄執行最後一行。

| 選項 | 用途 |
|---|---|
| `--hooks on` / `--hooks off` | 登記或移除自動收信的 hooks |
| `--auto-update on` / `--auto-update off` | 開啟或關閉支援的 CLI 自動更新 |
| `--auto-upgrade on` / `--auto-upgrade off` | 開啟或關閉 Agent Duet 自動升級 |
| `--default-mode review` / `--default-mode work` | 設定獨立諮詢的預設權限。`work` 可以改檔、執行指令，並略過一般的核准流程 |
| `--upgrade` | 更新官方 Git 副本並重新安裝 |
| `--no-login-prompt` / `--json` | 跳過互動登入提示，或輸出完整安裝結果 |

**移除前**，先到仍在合作的專案說「agent-duet 收工」。接著從儲存庫根目錄執行移除指令。

```sh
python -X utf8 agent-duet/scripts/install.py --uninstall
```

移除程式會取消工具註冊、移除相關 hooks，並將 skill 移到備份。各專案的信箱與使用者資料會保留。[完整安裝與維護說明](agent-duet/references/operations.md)

<a id="english"></a>

## English quick start

Agent Duet connects two **existing Codex and Claude Code conversations** on the same computer. Each keeps its own context. They can hand off work, review changes and send findings back without you copying replies between windows.

1. Install Python 3.10+, Git, Codex CLI and Claude Code. Sign in to both CLIs and run the [installer for your OS](#install).
2. Reopen both clients. In Codex Settings → Hooks or `/hooks`, review the [five Agent Duet entries](#hook-details) if prompted.
3. Pick 1–32 digits. Paste `Agent Duet 開配 0427` (“Agent Duet, pair with code 0427”) into **both** conversations within ten minutes, replacing `0427` with your own code. Keep leading zeros. Use a separate folder and code for each simultaneous pair.
4. Give the task to **one** side. Try “Suggest two edge cases for CSV import. Ask my paired Claude conversation to add a third. Wait for its reply and show me all three. Leave the files unchanged.”
5. Ask “Did Claude read it?” to check delivery. Say “Pause Agent Duet” to park the project or “Finish Agent Duet and save a handoff” when done.

## 開發與授權

核心只使用 Python 標準函式庫。你可以在儲存庫根目錄跑完整測試。

```sh
python -X utf8 -m unittest discover -s tests -v
```

[Skill](agent-duet/SKILL.md) · [原始碼](agent-duet/scripts) · [測試](tests) · [MIT 授權](LICENSE) · [設計參考](agent-duet/references/design-sources.md)
