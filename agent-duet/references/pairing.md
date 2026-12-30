# 用數字配對現有的兩個對話

先替每個專案自選一組數字。同一組對話使用同一個碼，同時進行的不同專案各用不同的碼。例如在專案 A 的 Codex 和 Claude Code 各說一次 **「Agent Duet 開配 0427」**，在專案 B 的兩邊各說一次 **「Agent Duet 開配 90518」**。這兩個對話可以有不同的標題和工作目錄。它們必須使用同一台電腦、同一個使用者的 Agent Duet 資料目錄。

若要指定工作，告訴其中一邊「Agent Duet 開配 0427。專案是 D:\demo，請先看現有測試，分工修好 CSV 匯入。」另一邊只要說「Agent Duet 開配 0427」。兩邊都不知道專案時，先在私人信箱交換訊息，等使用者指定工作範圍。若之後要把紀錄放在專案內，請在該專案用新碼配對，原信箱會留在本機。

| 你說 | 兩邊怎麼處理 |
|---|---|
| Agent Duet 開配 0427 | 先到的一方登記，另一方輸入相同數字後互相收到一封配對通知 |
| Agent Duet 開配 | 沒指定數字時，產生一組未使用的六位數字，回覆可以直接貼到另一邊的完整口令 |
| 撤回配對碼 0427 | 只有最初登記的對話能撤回還在等人的邀請 |
| 找回我的配對 | 依當前對話的 UUID 找回已登記的專案、搭檔、暫停狀態與未讀數，不會喚醒任何人 |
| 接著昨天做，先告訴我卡在哪 | 查信箱、最近一次交班、誰在改哪些檔案、還在跑的工作 |
| 先暫停 | 停止互相喚醒與排班，保留紀錄。換配對碼也不會偷偷恢復排班 |

## 配對碼與專案的關係

- 可以自訂 1 到 32 位數字。前導零有意義，`0427` 和 `427` 是不同的碼。多人共用帳號時不建議使用短碼。
- 十分鐘內配對，時間從第一次登記起算。配對成功後靠原始對話 UUID 和專案 ID 連線，配對碼到期不影響後續交接。
- 當作本機配對用的識別碼即可。知道數字不會授予檔案存取、執行工作、替使用者做決定或跨電腦連線的權限。
- 同一組碼遇到兩個 Codex、兩個 Claude、兩個不同的專案路徑，或同一專案已有別組搭檔時，都會拒絕衝突的請求。原配對與訊息會保留。
- 只有原對話能自動找回自己的信箱。另開一個同名視窗仍是新對話。已暫停的專案先由原配對確認繼續，結束的工作不要自行重啟。

## Agent procedure

1. On a code request, call `duet_pair` with your own provider and actual session UUID. Preserve the code as a string. Omit it when asked to generate a code. Use a known absolute project root if applicable. Never supply the host's scratch workspace merely because it is the current working directory. Omit an unknown root. Do not search other conversations or invent a session ID.
2. When a code is supplied, use `wait_seconds=30` to give the other side time to arrive. The tool releases the registration lock while waiting. If it returns `waiting`, show exactly the returned `paste_into_the_other_conversation` on its own line. If the user is asking about the format or showing examples, explain it without registering a code. No persistent timer is created. The second arrival requests one wake for the first if its wait has ended.
3. On `paired`, use the returned root, project_id, name and peer. Check the goal, particularly when `goal_check` is true. Acknowledge the incoming pairing notice after reading it. Confirm both directions with a fresh nonce and an independent fact from the other conversation before claiming verified connectivity. A matched code by itself proves only that both requests reached the same registry.
4. For a withdrawn invitation use `action=cancel` with the original code and session. To rediscover registered projects use `action=lookup` with the original provider and session. Check the active pair, never guess between multiple projects. If this installation predates the registry, join the known root once with the original UUID.
5. On handoff use `duet_inbox handoff=true`. Pending mail prioritizes unread cancellations, tasks and other unread messages ahead of already read work. For a chronological review use `after_id=0`, then follow `next_after_id` until absent. Add `peek=true` for diagnostics without changing receipts.

The per-user registration database is `~/.agent-duet/pairs.sqlite3`. An expired ticket is removed on the next registration request. Like the session registry and the project mailbox, it contains local project metadata and should stay out of version control.
