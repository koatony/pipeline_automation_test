# Schedule B 使用者決定

這裡只記使用者做的決定，不是稅務提示。doc-agent 必須照做，並在範圍聲明裡列出採用了哪些。

## D-001 Line 7a 第 2 題改由納稅人自答
- 決定：Line 7a 第 2 題（是否需要申報 FinCEN Form 114 / FBAR）作為 `taxpayer_attested` 的 raw_input，由納稅人直接回答是或否。不要寫規則去推算這一題的答案。
- 決定日期：2026-11-11

## D-002 利息與股利：所有 1099 都要列，同一筆只列一次
- 決定：`interest_income_entries`、`ordinary_dividend_entries` 的金額取自所有 1099，包括標題為 Consolidated Form 1099、1099 Consolidated Tax Statement、Tax Reporting Statement 的合併 1099；合併 1099 夾有 Supplemental Information 段落仍算正式稅表；1099-INT box 1 為 0 但 box 3 有金額仍要列。同一帳號的同一筆金額出現在多份文件（例如 1099 與券商股利明細）只列一次；帳號不同就分別列。
- 原因：run1 真實資料測試中，股利被 1099-DIV 與券商明細重複計入，或合併 1099 被誤當成年度摘要排除，造成 Line 2／Line 6 多算或少算（changelog #46–49）。
- 決定日期：2026-11-23

## D-003 K-1 股利排除 PTEP 時要發確認警告
- 決定：Schedule K-1 的一般股利扣除 PTEP（previously taxed earnings and profits）後才列入 Line 5 時，保留 `K1_PTEP_DIVIDEND_EXCLUDED` 這條 warning，請納稅人確認排除金額。金額怎麼扣不變。
- 原因：PTEP 金額不在 K-1 上直接列出（1065 要看 Schedule K-3 Part V，1120-S 由股東依自己的 PTEP 帳戶判定），擷取容易出錯；原文沒有規定要不要提示，由使用者裁決（Schedule B run3 round 4 的 F-019）。
- 決定日期：2026-11-25
