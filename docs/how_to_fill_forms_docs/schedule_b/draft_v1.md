# schedule_b 規則草稿

> 這份檔案由 `tools/render_draft.py` 從 `schema_v1.json` 自動產生，只給人閱讀。不要手動修改；要改規則請改 `schema_v1.json`。

- schedule: `schedule_b`
- version: `v1`
- revision: `4`
- supported_tax_years: `[2025]`

## 0. 範圍聲明

涵蓋 2025 年度 Schedule B (Form 1040) 全部三個部分：Part I 利息（Line 1–4，含賣方融資房貸利息優先列示並附買方資料、1099-INT 與 1099-OID 各金額欄的計入方式、Nominee Distribution／Accrued Interest／OID Adjustment／ABP Adjustment 四種扣減列、Line 3 的 Form 8815 排除額）、Part II 一般股利（Line 5–6，含 Nominee Distribution 扣減列）；Line 1 與 Line 5 也列入合夥人、S 公司股東、遺產或信託受益人 Schedule K-1 的應稅利息（Form 1065 box 5、Form 1120-S box 4、Form 1041 box 1）與一般股利（Form 1065 box 6a、Form 1120-S box 5a、Form 1041 box 2a，扣除可排除的 PTEP 金額）、Part III 境外帳戶與信託（Line 7a 兩題、7b、8），以及是否必須填寫本表與 Part III 的判斷。適用年度只有 2025：依據為 f1040sb--2025.pdf 表頭年度「2025」、Instructions for Schedule B (Form 1040) (2025)，以及三份 2025 年 Schedule K-1 說明（i1065sk1.pdf、i1120ssk.pdf、i1041sk1.pdf）。免稅利息（含 K-1 免稅利息）、提前解約罰金、扣繳稅款、境外稅額、資本利得分配、合格股利，以及 K-1 的股利等值、PTEP 判定、投資收入資訊、扣繳稅款、其他投資組合收入等其他欄位由別的表處理，列於 out_of_scope。Line 3 的排除額由 Form 8815 模組提供（外部依賴，未接上時以 0 計）。採用的使用者決定：D-001（Line 7a 第 2 題由納稅人以 fbar_filing_required 自答，不推算 FBAR 申報義務）；D-002（interest_income_entries、ordinary_dividend_entries 取自所有 1099，包括合併 1099、Consolidated Tax Statement、Tax Reporting Statement 及其 Supplemental Information；1099-INT box 1 為 0 但 box 3 有金額仍要列；同一帳號的同一筆金額出現在多份文件只列一次，帳號不同分別列；另以 POSSIBLE_DUPLICATE_INTEREST_ENTRY／POSSIBLE_DUPLICATE_DIVIDEND_ENTRY 警告可能的重複）。D-003（Schedule K-1 一般股利扣除 PTEP 後才列入 Line 5 時，保留 K1_PTEP_DIVIDEND_EXCLUDED 警告請納稅人確認排除金額；PTEP 扣除方式不變）。

來源文件：
- `{'file': 'f1040sb--2025.pdf', 'title': 'Schedule B (Form 1040) 2025', 'tax_year': 2025}`
- `{'file': 'Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf', 'title': 'Instructions for Schedule B (Form 1040) (2025)', 'tax_year': 2025}`
- `{'file': 'f1099int.pdf', 'title': 'Form 1099-INT (Rev. January 2024)', 'tax_year': None}`
- `{'file': 'i1099int.pdf', 'title': 'Instructions for Forms 1099-INT and 1099-OID (Rev. 01-2024)', 'tax_year': None}`
- `{'file': 'f1099div.pdf', 'title': 'Form 1099-DIV (Rev. January 2024)', 'tax_year': None}`
- `{'file': 'i1099div.pdf', 'title': 'Instructions for Form 1099-DIV (Rev. 01-2024)', 'tax_year': None}`
- `{'file': 'i1065sk1.pdf', 'title': "Partner's Instructions for Schedule K-1 (Form 1065) (2025)", 'tax_year': 2025}`
- `{'file': 'i1120ssk.pdf', 'title': "Shareholder's Instructions for Schedule K-1 (Form 1120-S) (2025)", 'tax_year': 2025}`
- `{'file': 'i1041sk1.pdf', 'title': 'Instructions for Schedule K-1 (Form 1041) for a Beneficiary (2025)', 'tax_year': 2025}`

## 1. raw_inputs

### `taxpayer_name`
- type: `string`
- required: `true`
- source_kind: `document`
- description: 申報書上的納稅人姓名（Schedule B 表頭 Name(s) shown on return），取自 Form 1040 或 1099 的 RECIPIENT'S name。
- typical_source: Form 1040 / 1099 RECIPIENT'S name

### `taxpayer_ssn`
- type: `string`
- required: `true`
- source_kind: `document`
- description: 納稅人社會安全號碼（Schedule B 表頭 Your social security number），取自 Form 1040。1099 上的 RECIPIENT'S TIN 可能只顯示末四碼，不可作為唯一來源。
- typical_source: Form 1040

### `tax_year`
- type: `integer`
- required: `true`
- source_kind: `document`
- description: 申報年度，取自 1099 的 For calendar year 欄或 Form 1040 年度。
- typical_source: Form 1099-INT / 1099-DIV For calendar year

### `interest_income_entries`
- type: `array<object{payer_name: string, form_type: string, account_number: string|null, int_box1_interest_income: number|null, int_box3_savings_bond_treasury_interest: number|null, int_box10_market_discount: number|null, int_box11_bond_premium: number|null, int_box12_treasury_bond_premium: number|null, oid_box1_original_issue_discount: number|null, oid_box2_other_periodic_interest: number|null, oid_box2_is_tax_exempt: boolean|null, oid_box5_market_discount: number|null, oid_box6_acquisition_premium: number|null, oid_box8_treasury_oid: number|null, oid_box10_bond_premium: number|null, nominee_amount: number|null, accrued_interest_paid: number|null, taxpayer_abp_adjustment: number|null, taxpayer_oid_adjustment: number|null}>`
- required: `false`
- when_missing: value `[]`；third_party_form `Form 1099-INT / Form 1099-OID`；confirm_when `never`；reason：每一筆都來自付款人寄發並申報給 IRS 的 Form 1099-INT 或 1099-OID（含券商替代報表）；未達 $10 寄發門檻而沒有表單的利息改列在 interest_without_form_entries。
- source_kind: `document`
- description: 每一份 Form 1099-INT 或 Form 1099-OID（含券商的替代報表）一筆。取自所有 1099，包括標題為 Consolidated Form 1099、1099 Consolidated Tax Statement、Tax Reporting Statement 的合併 1099 裡的 1099-INT／1099-OID 段落；合併 1099 夾有 Supplemental Information 段落仍算正式稅表。1099-INT box 1 為 0 但 box 3 有金額仍要列。同一帳號的同一筆金額出現在多份文件（例如 1099 與券商明細）只列一次；帳號不同就分別列。信用合作社、儲貸機構所稱的「股利」其實是利息，列在這裡（1099-INT box 1）；貨幣市場基金的股利列在 ordinary_dividend_entries（1099-DIV box 1a）。屬性：payer_name＝PAYER'S name（券商報表寫券商名稱）；form_type＝"1099-INT" 或 "1099-OID"（替代報表依它取代的表單填）；account_number＝Account number 欄，沒有則 null；int_box1_interest_income＝1099-INT box 1 Interest income；int_box3_savings_bond_treasury_interest＝1099-INT box 3 Interest on U.S. Savings Bonds and Treasury obligations；int_box10_market_discount＝1099-INT box 10 Market discount；int_box11_bond_premium＝1099-INT box 11 Bond premium；int_box12_treasury_bond_premium＝1099-INT box 12 Bond premium on Treasury obligations；oid_box1_original_issue_discount＝1099-OID box 1 Original issue discount；oid_box2_other_periodic_interest＝1099-OID box 2 Other periodic interest；oid_box2_is_tax_exempt＝這張 1099-OID 的債券是免稅債券（box 11 Tax-exempt OID 有金額，或 box 7 描述為市政債等免稅債），此時 box 2 是免稅利息，填 true，否則 false 或 null；oid_box5_market_discount＝1099-OID box 5 Market discount；oid_box6_acquisition_premium＝1099-OID box 6 Acquisition premium；oid_box8_treasury_oid＝1099-OID box 8 Original issue discount on U.S. Treasury obligations（可為負數，例如 TIPS 通縮調整）；oid_box10_bond_premium＝1099-OID box 10 Bond premium；nominee_amount＝這張表的應稅利息中實際屬於他人、納稅人只是名義收款人的金額（納稅人提供）；accrued_interest_paid＝納稅人在兩次付息日之間買進債券時付給賣方、而被計入這張 1099 的應計利息（納稅人提供，見成交單）；taxpayer_abp_adjustment＝付款人申報總額且未在 box 11／12（1099-OID box 10）列出、而由納稅人自行計算並選擇攤銷的應稅債券溢價（納稅人提供）；taxpayer_oid_adjustment＝付款人未在 box 6 列出、由納稅人自行計算而應少報的 OID 金額（只適用 1099-OID，納稅人提供）。沒有出現在表上的欄填 null。不要填 box 2 Early withdrawal penalty、box 4、box 6–9、box 13–17（1099-INT）或 box 3、4、7、9、11–14（1099-OID）；那些由別的表處理。
- typical_source: Form 1099-INT boxes 1, 3, 10, 11, 12；Form 1099-OID boxes 1, 2, 5, 6, 8, 10；合併 1099 的對應段落

### `interest_without_form_entries`
- type: `array<object{payer_name: string, amount: number, is_seller_financed_residence: boolean|null, buyer_ssn: string|null, buyer_address: string|null}>`
- required: `false`
- when_missing: value `[]`；third_party_form `null`；confirm_when `always`；question：系統假設你沒有 1099 以外的應稅利息（例如你出售房產並由買方分期付款的賣方融資利息、私人借款利息），請確認。；reason：賣方融資房貸利息與私人借款利息沒有寄給納稅人的第三方表單，只有納稅人自己知道。
- source_kind: `taxpayer_attested`
- description: 沒有 Form 1099-INT／1099-OID 的應稅利息，每個付款人一筆，由納稅人提供。屬性：payer_name＝付款人姓名（賣方融資時是買方姓名）；amount＝該付款人今年支付的應稅利息；is_seller_financed_residence＝這筆是納稅人出售住宅或其他房產、由買方作為個人住所使用、買方以房貸或其他賣方融資方式支付的利息時填 true，否則 false 或 null；buyer_ssn、buyer_address＝賣方融資時買方的 SSN（或其他 TIN）與地址，不是賣方融資時填 null。
- typical_source: 納稅人自行提供（賣方融資合約、借款紀錄）

### `ordinary_dividend_entries`
- type: `array<object{payer_name: string, account_number: string|null, box1a_ordinary_dividends: number|null, nominee_amount: number|null}>`
- required: `false`
- when_missing: value `[]`；third_party_form `Form 1099-DIV`；confirm_when `never`；reason：一般股利由付款人以 Form 1099-DIV（含券商替代報表）寄發並申報給 IRS；未達 $10 未寄發的部分由納稅人自行補列。
- source_kind: `document`
- description: 每一份 Form 1099-DIV（含券商替代報表）一筆。取自所有 1099，包括標題為 Consolidated Form 1099、1099 Consolidated Tax Statement、Tax Reporting Statement 的合併 1099 裡的 1099-DIV 段落；合併 1099 夾有 Supplemental Information 段落仍算正式稅表。同一帳號的同一筆股利出現在多份文件（例如 1099-DIV 與券商股利明細）只列一次；帳號不同就分別列。屬性：payer_name＝PAYER'S name（券商報表寫券商名稱）；account_number＝Account number 欄，沒有則 null；box1a_ordinary_dividends＝1099-DIV box 1a Total ordinary dividends（已包含 box 1b、box 5、box 6、box 2e）；nominee_amount＝box 1a 中實際屬於他人、納稅人只是名義收款人的金額（納稅人提供）。不要填 box 1b、2a–2f、3、4、5、7–16；那些由別的表處理。
- typical_source: Form 1099-DIV box 1a；合併 1099 的 1099-DIV 段落

### `schedule_k1_entries`
- type: `array<object{entity_name: string, k1_form: string, entity_ein: string|null, interest_income: number|null, ordinary_dividends: number|null, ptep_dividend_amount: number|null}>`
- required: `false`
- when_missing: value `[]`；third_party_form `Schedule K-1 (Form 1065) / Schedule K-1 (Form 1120-S) / Schedule K-1 (Form 1041)`；confirm_when `never`；reason：合夥、S 公司、遺產或信託把分配給納稅人的利息與股利寫在 Schedule K-1 寄給納稅人並報給 IRS；ptep_dividend_amount 取自同一實體寄發的 Schedule K-3 Part V（S 公司則依 K-1 box 5a 說明由股東依自己的 PTEP 帳戶判定），附屬於同一份 K-1，不另外提示。
- source_kind: `document`
- description: 每一份 Schedule K-1 一筆：合夥人收到的 Schedule K-1 (Form 1065)、S 公司股東收到的 Schedule K-1 (Form 1120-S)、遺產或信託受益人收到的 Schedule K-1 (Form 1041)。屬性：entity_name＝發出 K-1 的合夥、S 公司、遺產或信託名稱（K-1 Part I 的名稱欄）；k1_form＝K-1 所屬母表，只能寫 "1065"、"1120-S"、"1041" 之一；entity_ein＝該實體的 EIN，沒有則 null；interest_income＝應稅利息：Form 1065 K-1 box 5 Interest income、Form 1120-S K-1 box 4 Interest income、Form 1041 K-1 box 1 Interest income，空白填 null；ordinary_dividends＝一般股利：Form 1065 K-1 box 6a Ordinary dividends、Form 1120-S K-1 box 5a Ordinary dividends、Form 1041 K-1 box 2a Ordinary dividends，空白填 null；ptep_dividend_amount＝ordinary_dividends 中屬於以前年度已課稅盈餘（PTEP）而可排除的金額（Form 1065 依 Schedule K-3 Part V；Form 1120-S 由股東依自己的 PTEP 帳戶判定；Form 1041 不適用），沒有則 null。不要填 Form 1065 box 6b／Form 1120-S box 5b／Form 1041 box 2b 合格股利、Form 1065 box 6c 股利等值、免稅利息（Form 1065 box 18 code A、Form 1120-S box 16 code A）、扣繳稅款、投資收入資訊碼，那些由別的表處理。
- typical_source: Schedule K-1 (Form 1065) box 5、6a；Schedule K-1 (Form 1120-S) box 4、5a；Schedule K-1 (Form 1041) box 1、2a；Schedule K-3 Part V

### `has_foreign_financial_account`
- type: `boolean`
- required: `false`
- when_missing: value `false`；third_party_form `null`；confirm_when `always`；question：系統假設你在 2025 年任何時候都沒有位於美國境外的金融帳戶（含銀行、證券、券商帳戶，或有現金價值的保險／年金）的財務權益或簽名權，請確認。；reason：境外帳戶沒有寄給納稅人的美國第三方表單，只有納稅人自己知道。
- source_kind: `taxpayer_attested`
- description: Line 7a 第 1 題：2025 年任何時候，納稅人是否對位於外國的金融帳戶（銀行、證券、券商、存款、商品期貨或選擇權帳戶、有現金價值的保險或年金、共同基金份額等）擁有財務權益或簽名權。美國銀行的海外分行帳戶算境外帳戶；外國銀行在美國境內分行的帳戶不算。即使不需要申報 FinCEN Form 114 也要回答是。回答簽名權時不考慮 FinCEN Form 114 說明中的簽名權例外。
- typical_source: 納稅人自答

### `fbar_filing_required`
- type: `boolean`
- required: `false`
- when_missing: value `false`；third_party_form `null`；confirm_when `has_foreign_financial_account 為 true`；question：系統假設你不需要申報 FinCEN Form 114（FBAR），請依 FinCEN Form 114 說明確認。；reason：是否須申報 FBAR 由納稅人依 FinCEN Form 114 說明自行判斷（使用者決定 D-001），沒有第三方表單。
- source_kind: `taxpayer_attested`
- description: Line 7a 第 2 題（使用者決定 D-001，由納稅人直接回答）：納稅人是否需要申報 FinCEN Form 114（FBAR）來報告上述境外帳戶的財務權益或簽名權。依 FinCEN Form 114 及其說明的申報要件與例外判斷，系統不推算。
- typical_source: 納稅人自答

### `fbar_foreign_countries`
- type: `array<string>`
- required: `false`
- when_missing: value `[]`；third_party_form `null`；confirm_when `fbar_filing_required 為 true`；question：你表示需要申報 FinCEN Form 114，但沒有提供境外帳戶所在國家，請列出國家名稱。；reason：境外帳戶所在國家只有納稅人自己知道。
- source_kind: `taxpayer_attested`
- description: Line 7b：需要申報 FinCEN Form 114 時，境外金融帳戶所在的國家名稱，每個國家一個字串。
- typical_source: 納稅人自答

### `foreign_trust_distribution_or_grantor_or_transferor`
- type: `boolean`
- required: `false`
- when_missing: value `false`；third_party_form `null`；confirm_when `always`；question：系統假設你在 2025 年沒有從外國信託收到分配（含現金或有價證券的借款），也不是外國信託的設立人或移轉人，請確認。；reason：外國信託的往來沒有寄給納稅人的美國第三方表單，只有納稅人自己知道。
- source_kind: `taxpayer_attested`
- description: Line 8：2025 年納稅人是否從外國信託收到分配（現金或有價證券的借款一般也視為分配），或是外國信託的設立人（grantor）或移轉人（transferor）。
- typical_source: 納稅人自答

## 2. derived_objects

### `interest_entry_gross_amounts`
- type: `array<number>`
- description: interest_income_entries 每一筆依表單應計入 Line 1 的應稅利息總額（尚未扣減），順序與 interest_income_entries 相同。
- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  對 interest_income_entries 的第 i 筆（以下屬性為 null 時一律以 0 計）（form_type 一律去除前後空白後，以區分大小寫的完全比對判斷是否為 "1099-INT" 或 "1099-OID"；例如 "1099-int" 不算 "1099-INT"）：form_type 為 "1099-INT" 時，第 i 個值 = int_box1_interest_income + int_box3_savings_bond_treasury_interest + int_box10_market_discount。form_type 為 "1099-OID" 時，第 i 個值 = oid_box1_original_issue_discount + oid_box5_market_discount + oid_box8_treasury_oid + （oid_box2_is_tax_exempt 為 true 時 0，否則 oid_box2_other_periodic_interest）。oid_box8_treasury_oid 為負數時照負數相加，結果可能為負。 form_type 不是這兩者時，第 i 個值為 0。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Line 1: "Taxable interest generally should be shown on your Forms 1099-INT, Forms 1099-OID, or substitute statements. Include interest from series EE, H, HH, and I U.S. savings bonds. Also include any accrued market discount that is includible in income"; Tax-exempt interest: "tax-exempt stated interest should be shown in box 8 of Form 1099-INT or, for a tax-exempt OID bond, in box 2 of Form 1099-OID"; f1099int.pdf Box 3: "This interest is not included in box 1"; i1099int.pdf Box 8 (1099-OID): "Do not include this amount in box 1 ... The amount in box 8 may be a negative number".

### `interest_entry_listed_amounts`
- type: `array<number>`
- description: interest_income_entries 每一筆實際列在 Line 1 的金額，順序與 interest_income_entries 相同。
- depends_on: raw_inputs: —；derived_objects: `interest_entry_gross_amounts`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  第 i 個值 = max(0, interest_entry_gross_amounts 的第 i 個值)。

- provenance: `pretrained_knowledge`

### `tips_deflation_excess_total`
- type: `number`
- description: 1099-OID box 8 通縮調整（負數）超過同一筆其他利息與 OID 的部分合計；這部分不在本表扣除，另由 out_of_scope 的 tips_deflation_excess 處理。
- depends_on: raw_inputs: —；derived_objects: `interest_entry_gross_amounts`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_entry_gross_amounts 每一個值的 max(0, −值)。

- provenance: `pretrained_knowledge`

### `interest_entry_abp_adjustments`
- type: `array<number>`
- description: interest_income_entries 每一筆的應稅債券溢價攤銷減少額（ABP Adjustment），順序與 interest_income_entries 相同。
- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  對 interest_income_entries 的第 i 筆（屬性為 null 時以 0 計）（form_type 一律去除前後空白後，以區分大小寫的完全比對判斷是否為 "1099-INT" 或 "1099-OID"；例如 "1099-int" 不算 "1099-INT"）：form_type 為 "1099-INT" 時，第 i 個值 = min(int_box11_bond_premium, int_box1_interest_income) + min(int_box12_treasury_bond_premium, int_box3_savings_bond_treasury_interest) + taxpayer_abp_adjustment。form_type 為 "1099-OID" 時，第 i 個值 = （oid_box2_is_tax_exempt 為 true 時 0，否則 min(oid_box10_bond_premium, oid_box2_other_periodic_interest)）+ taxpayer_abp_adjustment。 form_type 不是這兩者時，第 i 個值為 0（taxpayer_abp_adjustment 也不計入）。

- provenance: `pretrained_knowledge`

### `bond_premium_excess_total`
- type: `number`
- description: 表上列出的債券溢價攤銷超過對應利息的部分合計；這部分不在本表扣除，另由 out_of_scope 的 excess_bond_premium_deduction 處理。
- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  對 interest_income_entries 每一筆（屬性為 null 時以 0 計）（form_type 一律去除前後空白後，以區分大小寫的完全比對判斷是否為 "1099-INT" 或 "1099-OID"；例如 "1099-int" 不算 "1099-INT"）：form_type 為 "1099-INT" 時取 max(0, int_box11_bond_premium − int_box1_interest_income) + max(0, int_box12_treasury_bond_premium − int_box3_savings_bond_treasury_interest)；form_type 為 "1099-OID" 且 oid_box2_is_tax_exempt 不為 true 時取 max(0, oid_box10_bond_premium − oid_box2_other_periodic_interest)；其他情況（含 form_type 不是這兩者）取 0。把每一筆的值加總。

- provenance: `pretrained_knowledge`

### `interest_entry_oid_adjustments`
- type: `array<number>`
- description: interest_income_entries 每一筆的 OID 減少額（OID Adjustment），順序與 interest_income_entries 相同。
- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  對 interest_income_entries 的第 i 筆（屬性為 null 時以 0 計）（form_type 一律去除前後空白後，以區分大小寫的完全比對判斷是否為 "1099-INT" 或 "1099-OID"；例如 "1099-int" 不算 "1099-INT"）：form_type 為 "1099-OID" 時，第 i 個值 = oid_box6_acquisition_premium + taxpayer_oid_adjustment；form_type 為 "1099-INT" 或不是這兩者時為 0（taxpayer_oid_adjustment 也不計入）。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Original issue discount (OID): "If you are reporting OID in an amount less than the amount shown in box 1 or box 8 of Form 1099-OID, follow the rules earlier under Nominees ... But identify the amount to be subtracted as 'OID Adjustment.'"; i1099int.pdf Box 6. Acquisition Premium: "enter the amount of premium amortization ... If you reported a net amount of OID in box 1, 8, or 11, as applicable, leave this box blank."

### `seller_financed_interest_total`
- type: `number`
- description: 賣方融資房貸利息（買方作為個人住所）合計。
- depends_on: raw_inputs: `interest_without_form_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_without_form_entries 中 is_seller_financed_residence 為 true 的每一筆 amount。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Seller-financed mortgages: "If you sold your home or other property and the buyer used the property as a personal residence, list first any interest the buyer paid you on a mortgage or other form of seller financing."

### `other_interest_without_form_total`
- type: `number`
- description: 沒有 1099 且不是賣方融資住宅的其他應稅利息合計。
- depends_on: raw_inputs: `interest_without_form_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_without_form_entries 中 is_seller_financed_residence 不為 true（false 或 null）的每一筆 amount。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Line 1: "Report on line 1 all of your taxable interest. ... List each payer's name and the amount."

### `k1_interest_total`
- type: `number`
- description: 所有 Schedule K-1 的應稅利息合計（列在 Line 1）。
- depends_on: raw_inputs: `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 schedule_k1_entries 每一筆的 interest_income（null 以 0 計）。

- provenance: `cited`
- citation: i1065sk1.pdf Box 5: "Report interest income on Form 1040 or 1040-SR, line 2b."；i1120ssk.pdf Box 4: "Report interest income on Form 1040 or 1040-SR, line 2b."；i1041sk1.pdf Box 1: "This amount is reported on line 2b of Form 1040 or 1040-SR and Schedule B (Form 1040), Part I, line 1, if applicable."

### `line_1_subtotal`
- type: `number`
- description: Line 1 所有付款人列的小計（扣減前）。
- depends_on: raw_inputs: —；derived_objects: `seller_financed_interest_total`, `interest_entry_listed_amounts`, `other_interest_without_form_total`, `k1_interest_total`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  line_1_subtotal = seller_financed_interest_total + interest_entry_listed_amounts 所有值的合計 + k1_interest_total + other_interest_without_form_total。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Nominees: "Under your last entry on line 1, put a subtotal of all interest listed on line 1."

### `interest_nominee_total`
- type: `number`
- description: Line 1 的 Nominee Distribution 扣減額。
- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_income_entries 每一筆的 nominee_amount（null 以 0 計）。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Nominees: "Below this subtotal, enter 'Nominee Distribution' and show the total interest you received as a nominee. Subtract this amount from the subtotal and enter the result on line 2."

### `accrued_interest_total`
- type: `number`
- description: Line 1 的 Accrued Interest 扣減額。
- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_income_entries 每一筆的 accrued_interest_paid（null 以 0 計）。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Accrued interest: "If you received a Form 1099 for interest as a purchaser of a bond with accrued interest, follow the rules earlier under Nominees to see how to report the accrued interest. But identify the amount to be subtracted as 'Accrued Interest.'"

### `oid_adjustment_total`
- type: `number`
- description: Line 1 的 OID Adjustment 扣減額。
- depends_on: raw_inputs: —；derived_objects: `interest_entry_oid_adjustments`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_entry_oid_adjustments 的所有值。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Original issue discount (OID): "identify the amount to be subtracted as 'OID Adjustment.'"

### `abp_adjustment_total`
- type: `number`
- description: Line 1 的 ABP Adjustment 扣減額。
- depends_on: raw_inputs: —；derived_objects: `interest_entry_abp_adjustments`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 interest_entry_abp_adjustments 的所有值。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Amortizable bond premium: "If you elect to reduce your interest income on a taxable bond by the amount of taxable amortizable bond premium, follow the rules earlier under Nominees to see how to report the interest. But identify the amount to be subtracted as 'ABP Adjustment.'"

### `dividend_subtotal`
- type: `number`
- description: Line 5 所有付款人列（1099-DIV 與 Schedule K-1）的小計（扣減前）。
- depends_on: raw_inputs: `ordinary_dividend_entries`；derived_objects: `k1_dividend_total`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  dividend_subtotal = ordinary_dividend_entries 每一筆 box1a_ordinary_dividends 的合計（null 以 0 計）+ k1_dividend_total。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Line 5: "Report on line 5 all of your ordinary dividends. This amount should be shown in box 1a of your Forms 1099-DIV or substitute statements."；i1041sk1.pdf Box 2a: "This amount is reported on line 3b of Form 1040 or 1040-SR and Schedule B (Form 1040), Part II, line 5, if applicable."

### `k1_dividend_listed_amounts`
- type: `array<number>`
- description: schedule_k1_entries 每一筆實際列在 Line 5 的一般股利（扣除 PTEP 後），順序與 schedule_k1_entries 相同。
- depends_on: raw_inputs: `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  對 schedule_k1_entries 的第 i 筆：值 = ordinary_dividends（null 以 0 計）− ptep_dividend_amount（null 以 0 計）。ptep_dividend_amount 大於 ordinary_dividends 時由 K1_PTEP_EXCEEDS_DIVIDENDS 擋下，不計算。

- provenance: `cited`
- citation: i1065sk1.pdf Box 6a: "Report ordinary dividends on Form 1040 or 1040-SR, line 3b. ... Don't include the amount attributable to PTEP in your annual PTEP accounts on Form 1040 or 1040-SR, line 3b."；i1120ssk.pdf Box 5a: "Report ordinary dividends on Form 1040 or 1040-SR, line 3b. The amount in box 5a may be attributable to previously taxed earnings and profits (PTEP) ... You will need to determine the amount of the ordinary dividends that are attributable to PTEP"；i1041sk1.pdf Box 2a: "This amount is reported on line 3b of Form 1040 or 1040-SR and Schedule B (Form 1040), Part II, line 5, if applicable."

### `k1_dividend_total`
- type: `number`
- description: 所有 Schedule K-1 列在 Line 5 的一般股利合計。
- depends_on: raw_inputs: —；derived_objects: `k1_dividend_listed_amounts`；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  k1_dividend_total = k1_dividend_listed_amounts 所有值的合計（清單為空時為 0）。

- provenance: `cited`
- citation: i1065sk1.pdf Box 6a: "Report ordinary dividends on Form 1040 or 1040-SR, line 3b. ... Don't include the amount attributable to PTEP in your annual PTEP accounts on Form 1040 or 1040-SR, line 3b."；i1120ssk.pdf Box 5a: "Report ordinary dividends on Form 1040 or 1040-SR, line 3b. The amount in box 5a may be attributable to previously taxed earnings and profits (PTEP) ... You will need to determine the amount of the ordinary dividends that are attributable to PTEP"；i1041sk1.pdf Box 2a: "This amount is reported on line 3b of Form 1040 or 1040-SR and Schedule B (Form 1040), Part II, line 5, if applicable."

### `dividend_nominee_total`
- type: `number`
- description: Line 5 的 Nominee Distribution 扣減額。
- depends_on: raw_inputs: `ordinary_dividend_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- rule:

  加總 ordinary_dividend_entries 每一筆的 nominee_amount（null 以 0 計）。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, Part II Nominees: "Below this subtotal, enter 'Nominee Distribution' and show the total ordinary dividends you received as a nominee. Subtract this amount from the subtotal and enter the result on line 6."

### `part_iii_required`
- type: `boolean`
- description: 是否必須填寫 Part III。
- depends_on: raw_inputs: `has_foreign_financial_account`, `foreign_trust_distribution_or_grantor_or_transferor`；derived_objects: —；result_fields: `line_4_taxable_interest`, `line_6_ordinary_dividends`；irs_constants: `SCHEDULE_B_INCOME_THRESHOLD`；external_dependencies: —
- rule:

  下列任一成立時為 true，否則為 false：line_4_taxable_interest > SCHEDULE_B_INCOME_THRESHOLD；line_6_ordinary_dividends > SCHEDULE_B_INCOME_THRESHOLD；has_foreign_financial_account 為 true；foreign_trust_distribution_or_grantor_or_transferor 為 true。

- provenance: `cited`
- citation: f1040sb--2025.pdf: "Note: If line 4 is over $1,500, you must complete Part III." "Note: If line 6 is over $1,500, you must complete Part III." "You must complete this part if you (a) had over $1,500 of taxable interest or ordinary dividends; (b) had a foreign account; or (c) received a distribution from, or were a grantor of, or a transferor to, a foreign trust."

### `schedule_b_required`
- type: `boolean`
- description: 依 General Instructions 是否必須附上 Schedule B。
- depends_on: raw_inputs: —；derived_objects: `part_iii_required`, `seller_financed_interest_total`, `accrued_interest_total`, `oid_adjustment_total`, `abp_adjustment_total`, `interest_nominee_total`, `dividend_nominee_total`；result_fields: `line_3_excludable_savings_bond_interest`；irs_constants: —；external_dependencies: —
- rule:

  下列任一成立時為 true，否則為 false：part_iii_required 為 true；seller_financed_interest_total > 0；accrued_interest_total > 0；oid_adjustment_total > 0；abp_adjustment_total > 0；line_3_excludable_savings_bond_interest > 0；interest_nominee_total > 0；dividend_nominee_total > 0。

- provenance: `cited`
- citation: Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf, General Instructions: "Use Schedule B (Form 1040) if any of the following applies. You had over $1,500 of taxable interest or ordinary dividends. You received interest from a seller-financed mortgage and the buyer used the property as a personal residence. You have accrued interest from a bond. You are reporting original issue discount (OID) of less than the amount shown on Form 1099-OID. You are reporting interest income of less than the amount shown on a Form 1099 due to amortizable bond premium. You are claiming the exclusion of interest from series EE or I U.S. savings bonds issued after 1989. You received interest or ordinary dividends as a nominee. You had a financial interest in, or signature authority over, a financial account in a foreign country or you received a distribution from, or were a grantor of, or transferor to, a foreign trust."

## 3. missing_source

| id | drafted_basis | needed_document | status |
|---|---|---|---|
| `interest_entry_listed_amounts` | TIPS 等通膨連動債的通縮調整（1099-OID box 8 負數）先抵減同一債券當年的利息與 OID，超過部分不得使 Line 1 的該列為負（Treas. Reg. §1.1275-7(f)(1)）。 | Pub. 550 / Pub. 1212（通膨連動債通縮調整）、Treas. Reg. §1.1275-7(f) | `pending` |
| `tips_deflation_excess_total` | 通縮調整超過當年利息與 OID 的部分，依 Treas. Reg. §1.1275-7(f)(1)(ii)–(iii) 在先前已計入的範圍內作為一般損失，其餘遞延；不在 Schedule B 處理。 | Pub. 550 / Pub. 1212、Treas. Reg. §1.1275-7(f) | `pending` |
| `interest_entry_abp_adjustments` | 1099-INT box 11／12 與 1099-OID box 10 列出金額表示付款人申報總額、納稅人未通知不攤銷，視為已選擇 §171 攤銷；當年可抵減的溢價以該債券當年利息為上限（Treas. Reg. §1.171-2(a)(4)），以 box 1 對 box 11、box 3 對 box 12、box 2 對 box 10 作為上限近似。 | Pub. 550（Bond Premium Amortization）、Treas. Reg. §1.171-2(a)(4) | `pending` |
| `bond_premium_excess_total` | 溢價攤銷超過當年利息的部分，依 Treas. Reg. §1.171-2(a)(4)(i) 在先前已計入利息的範圍內可扣除（個人在 Schedule A 其他扣除），其餘遞延；不在 Schedule B 扣減。 | Pub. 550、Treas. Reg. §1.171-2(a)(4) | `pending` |
| `NEGATIVE_AMOUNT` | 1099 各金額欄依定義為非負；說明書只明示 1099-OID box 8 可為負數，其餘負值視為擷取錯誤。 | General Instructions for Certain Information Returns（金額欄格式） | `pending` |
| `INVALID_INTEREST_FORM_TYPE` | form_type 決定使用哪些 box 計算，非 1099-INT／1099-OID 的值無法計算。 | 無（資料完整性檢查） | `pending` |
| `INTEREST_BOX_FORM_MISMATCH` | 1099-INT 與 1099-OID 的 box 號意義不同，同一筆混填會造成漏算或錯算。 | 無（資料完整性檢查） | `pending` |
| `ENTRY_REDUCTIONS_EXCEED_INTEREST` | Nominee、Accrued Interest、OID、ABP 扣減都是從同一張 1099 已列入的金額中減除，不可超過該筆列入的金額。 | Pub. 550（Nominee distributions、Accrued interest on bonds） | `pending` |
| `OID_ADJUSTMENT_EXCEEDS_OID` | acquisition premium 攤銷只能把 OID 減到 0（Treas. Reg. §1.1272-2(b)(4)），OID Adjustment 不可超過 box 1 + box 8。 | Pub. 1212、Treas. Reg. §1.1272-2(b)(4) | `pending` |
| `TIPS_DEFLATION_EXCEEDS_INTEREST` | 見 tips_deflation_excess_total。 | Pub. 550 / Pub. 1212、Treas. Reg. §1.1275-7(f) | `pending` |
| `LINE_3_EXCEEDS_LINE_2` | Form 8815 排除額以已計入的合格儲蓄債券利息為上限，不會超過 Line 2，否則 Line 4 為負。 | Form 8815 及其說明 | `pending` |
| `NEGATIVE_FORM_8815_EXCLUSION` | 排除額不可能為負數。 | Form 8815 及其說明 | `pending` |
| `DIVIDEND_NOMINEE_EXCEEDS_AMOUNT` | 名義收款人扣減額只能是該 1099-DIV box 1a 中屬於他人的部分，不可超過 box 1a。 | Pub. 550（Nominees） | `pending` |
| `POSSIBLE_DUPLICATE_INTEREST_ENTRY` | 使用者決定 D-002：同一帳號的同一筆金額出現在多份文件只列一次，系統以付款人、帳號、金額都相同提示可能重複。 | 無（使用者決定 D-002 的落實檢查） | `pending` |
| `POSSIBLE_DUPLICATE_DIVIDEND_ENTRY` | 同 POSSIBLE_DUPLICATE_INTEREST_ENTRY（使用者決定 D-002）。 | 無（使用者決定 D-002 的落實檢查） | `pending` |
| `INVALID_K1_FORM_TYPE` | Schedule K-1 只有 Form 1065、1120-S、1041 三種母表會流到本表；其他寫法視為擷取錯誤，無法判斷適用哪一份說明。 | 無（資料完整性檢查） | `pending` |
| `K1_PTEP_EXCEEDS_DIVIDENDS` | 可排除的 PTEP 金額只能是該 K-1 一般股利中的一部分，不可超過一般股利本身。 | Partner's Instructions for Schedule K-3 (Form 1065) Part V / Pub. 550 | `pending` |
| `K1_PTEP_ON_ESTATE_TRUST_K1` | i1041sk1.pdf 的 Box 2a 說明只寫一般股利照列 Schedule B Line 5，沒有提到 PTEP 排除；遺產或信託 K-1 出現 PTEP 排除額時視為可能填錯欄位而提示。 | Instructions for Form 1041（分配可排除 PTEP 的處理） | `pending` |

## 4. out_of_scope

### `tax_exempt_interest`
- description: 免稅利息：1099-INT box 8、免稅 OID 債券的 1099-OID box 2 與 box 11、1099-DIV box 12 免稅利息股利。另含 Schedule K-1 (Form 1065) box 18 code A、Schedule K-1 (Form 1120-S) box 16 code A 的免稅利息。
- reason: Instructions for Schedule B: "Don't report on line 1 any tax-exempt interest." "Enter the total on line 2a of your Form 1040 or 1040-SR." "Also include on line 2a ... any exempt-interest dividends ... box 12 of Form 1099-DIV."；i1065sk1.pdf Box 18 Code A: "Individual partners include this amount on Form 1040 or 1040-SR, line 2a."；i1120ssk.pdf Box 16 Code A: "Individual shareholders include this amount on Form 1040 or 1040-SR, line 2a."
- routes_to: form_1040.line_2a

### `tax_exempt_bond_premium`
- description: 免稅債券溢價攤銷（1099-INT box 13）與免稅 OID 的 acquisition premium 淨額計算。
- reason: Instructions for Schedule B: "if you acquired a tax-exempt bond at a premium, only report the net amount of tax-exempt interest on line 2a of your Form 1040"。
- routes_to: form_1040.line_2a

### `specified_private_activity_bond_interest`
- description: 特定私人活動債券利息（1099-INT box 9、1099-DIV box 13）。
- reason: Instructions for Schedule B: "If an amount is shown in box 9 of Form 1099-INT, you must generally report it on line 2g of Form 6251."
- routes_to: form_6251

### `early_withdrawal_penalty`
- description: 提前解約罰金（1099-INT box 2、1099-OID box 3）。
- reason: f1099int.pdf Box 2: "You may deduct this amount to figure your adjusted gross income ... See the Instructions for Form 1040 to see where to take the deduction." 屬於調整項，不減少 Schedule B 利息。
- routes_to: schedule_1

### `backup_withholding`
- description: 預扣稅款（1099-INT box 4、1099-OID box 4、1099-DIV box 4）。
- reason: f1099int.pdf Box 4: "Include this amount on your income tax return as tax withheld."
- routes_to: form_1040.line_25b

### `k1_backup_withholding`
- description: Schedule K-1 的預扣稅款：Schedule K-1 (Form 1065) code O、Schedule K-1 (Form 1120-S) box 13 code O、Schedule K-1 (Form 1041) box 13 code B。
- reason: i1065sk1.pdf／i1120ssk.pdf Code O: "Include this amount in the total you enter on Form 1040 or 1040-SR, line 25c"；i1041sk1.pdf Box 13 Code B: "Include this amount on line 25c of your Form 1040 or 1040-SR"
- routes_to: form_1040.line_25c

### `foreign_tax_paid`
- description: 境外稅額與國家（1099-INT box 6、7；1099-DIV box 7、8）；Schedule K-1 (Form 1065) box 16 與 Schedule K-3、Schedule K-1 (Form 1120-S) 境外交易碼 Foreign taxes paid or accrued 的境外稅額。
- reason: f1099int.pdf Box 6: "You may be able to claim this tax as a deduction or a credit on your Form 1040 or 1040-SR."；i1120ssk.pdf Code F: "Foreign taxes paid or accrued."（依 Form 1116 申報抵減）
- routes_to: form_1116

### `tax_credit_bond_credit`
- description: 稅額抵減債券（clean renewable energy bonds 等）的抵減額；其計入 box 1 的金額仍照列 Line 1。
- reason: f1099int.pdf Box 1: "May also show the total amount of the credits from clean renewable energy bonds ... For more information, see Form 8912."
- routes_to: form_8912

### `k1_credit_bond_interest_basis_adjustment`
- description: Schedule K-1 (Form 1065) box 5 含清潔再生能源債券抵減利息時，合夥人須相應減少合夥權益基礎；利息本身仍照列 Line 1。
- reason: i1065sk1.pdf Box 5: "Because the basis of your interest in the partnership has been increased by your share of the interest income from these credits, you must reduce your basis by the same amount. See the line 4d instructions for the Worksheet for Adjusting the Basis of a Partner's Interest in the Partnership."
- routes_to: partner_basis_worksheet

### `excess_bond_premium_deduction`
- description: 應稅債券溢價攤銷超過當年利息的部分（bond_premium_excess_total）。
- reason: f1099int.pdf Box 11: "If the amount in box 11 is greater than the amount of interest paid on the covered security, see Regulations section 1.171-2(a)(4)." 超過部分依該規定作為扣除，不在 Schedule B 扣減（判斷依據：稅法知識）。
- routes_to: schedule_a

### `tips_deflation_excess`
- description: 通膨連動債通縮調整超過同一債券當年利息與 OID 的部分（tips_deflation_excess_total）。
- reason: i1099int.pdf Box 8: "The amount in box 8 may be a negative number (for example, if a Treasury Inflation Protected Security has a deflation adjustment for the year)." 超過部分依 Treas. Reg. §1.1275-7(f) 作為一般損失或遞延，不在 Schedule B 處理（判斷依據：稅法知識）。
- routes_to: schedule_1

### `savings_bond_exclusion_computation`
- description: Series EE／I 儲蓄債券用於教育費用的排除額計算本身。
- reason: Instructions for Schedule B Line 3: "See Form 8815 at IRS.gov/Form8815 for details." 本表只取 Form 8815 的結果。
- routes_to: form_8815

### `qualified_dividends`
- description: 合格股利（1099-DIV box 1b；Schedule K-1 (Form 1065) box 6b、Schedule K-1 (Form 1120-S) box 5b、Schedule K-1 (Form 1041) box 2b）。
- reason: f1099div.pdf Box 1b: "See the Instructions for Form 1040 for how to determine this amount and where to report."；i1065sk1.pdf Box 6b、i1120ssk.pdf Box 5b: "Report any qualified dividends on Form 1040 or 1040-SR, line 3a."；i1041sk1.pdf Box 2b: "This amount is reported on line 3a of Form 1040 or 1040-SR."
- routes_to: form_1040.line_3a

### `k1_ptep_determination`
- description: 判定 Schedule K-1 一般股利中有多少屬於 PTEP（以前年度已課稅盈餘）的計算本身；本表只使用 schedule_k1_entries 的 ptep_dividend_amount 結果。
- reason: i1065sk1.pdf Box 6a: "Use Schedule K-3, Part V, to determine your share of distributions ... attributable to PTEP"；i1120ssk.pdf Box 5a: "You will need to determine the amount ... attributable to PTEP in your annual PTEP accounts."
- routes_to: schedule_k3 / 納稅人的 PTEP 帳戶紀錄

### `k1_dividend_equivalents`
- description: Schedule K-1 (Form 1065) box 6c 股利等值。
- reason: i1065sk1.pdf Box 6c: "Dividend equivalents aren't reported on Form 1040 or 1040-SR. ... The ordinary dividends amount in box 6a doesn't include the amount of dividend equivalents."
- routes_to: none

### `k1_dividends_received_deduction_statement`
- description: Schedule K-1 (Form 1065) 附表列出的 section 243／245／245A 股利收入扣除資格與混合股利資訊。
- reason: 這些是公司股東才可主張的股利收入扣除資訊（判斷依據：IRC §243、§245、§245A 只適用於公司）；個人合夥人照列 box 6a 一般股利，不另作扣除。i1065sk1.pdf Box 6b: "The partnership attached a statement ... identifying the dividends included in box 6a or 6b that are: Eligible for the deduction for dividends received under section 243(a), (b), or (c) ..."
- routes_to: none

### `capital_gain_distributions`
- description: 資本利得分配及其細項（1099-DIV box 2a–2f）。
- reason: f1099div.pdf Box 2a: "See How To Report in the Instructions for Schedule D (Form 1040)."
- routes_to: schedule_d

### `nondividend_distributions`
- description: 非股利分配／資本返還（1099-DIV box 3）。
- reason: f1099div.pdf Box 3: "Shows a return of capital. To the extent of your cost (or other basis) in the stock, the distribution reduces your basis and is not taxable. Any amount received in excess of your basis is taxable to you as capital gain."
- routes_to: schedule_d

### `liquidation_distributions`
- description: 清算分配（1099-DIV box 9、10）。
- reason: i1099div.pdf: "Boxes 9 and 10 apply only to corporations in partial or complete liquidation. Do not include these amounts in box 1a or 1b."
- routes_to: schedule_d

### `section_199a_dividends`
- description: Section 199A 股利（1099-DIV box 5；Schedule K-1 (Form 1041) box 14 附表的 Section 199A dividends）的 QBI 扣除。
- reason: f1099div.pdf Box 5: "See the instructions for Form 8995 and Form 8995-A."；i1041sk1.pdf Box 14: "Section 199A dividends. ... See the instructions for Form 8995 or Form 8995-A, as applicable."
- routes_to: form_8995

### `substitute_payments_in_lieu_of_dividends`
- description: 借券期間券商支付的代替股利款。
- reason: i1099div.pdf: "Substitute payments in lieu of dividends ... see the instructions for box 8 under Specific Instructions for Form 1099-MISC"，不是股利。
- routes_to: schedule_1

### `life_insurance_and_esop_distributions_on_1099r`
- description: 人壽保險契約與員工持股計畫的應稅股利分配（以 Form 1099-R 申報者）。
- reason: i1099div.pdf: "Taxable dividend distributions from life insurance contracts and employee stock ownership plans. These are reported on Form 1099-R."
- routes_to: form_1099_r

### `nominee_information_returns`
- description: 名義收款人須為實際所有人寄發 Form 1099-INT／1099-DIV 並向 IRS 申報 Form 1096。
- reason: Instructions for Schedule B: "you must give the actual owner a Form 1099-INT (unless the owner is your spouse) and file Forms 1096 and 1099-INT with the IRS."
- routes_to: form_1099_int / form_1099_div / form_1096

### `partnership_interest_nominee_reporting`
- description: 以名義人身分持有合夥權益者須向合夥提供實際所有人資料並轉交 K-1 資訊。
- reason: i1065sk1.pdf Nominee Reporting: "Any person who holds an interest in a partnership as a nominee for another person must furnish to the partnership ... the name, address, and identifying number of the nominee and such other person"
- routes_to: partnership_nominee_statement

### `fbar_filing`
- description: FinCEN Form 114（FBAR）本身的申報與申報義務判斷。
- reason: Instructions for Schedule B: "you must electronically file FinCEN Form 114 with Treasury's Financial Crimes Enforcement Network ... Do not attach FinCEN Form 114 to your tax return." 申報義務依使用者決定 D-001 由納稅人自答。
- routes_to: fincen_form_114

### `specified_foreign_financial_assets`
- description: Form 8938 境外金融資產申報。
- reason: Instructions for Schedule B Part III: "Regardless of whether you are required to file FinCEN Form 114 (FBAR), you may be required to file Form 8938"。
- routes_to: form_8938

### `foreign_trust_reporting`
- description: 外國信託的 Form 3520／3520-A 申報。
- reason: Instructions for Schedule B Line 8: "you may have to file Form 3520." "Don't attach Form 3520 to Form 1040"；"you are also responsible for ensuring that the foreign trust files Form 3520-A."
- routes_to: form_3520

### `foreign_corporation_reporting`
- description: 擔任外國公司董監事或持有 10% 以上股份時的 Form 5471。
- reason: Instructions for Schedule B Part II: "You may have to file Form 5471 if, in 2025, you were an officer or director of a foreign corporation."
- routes_to: form_5471

### `investment_expenses`
- description: 1099-INT box 5、1099-DIV box 6 的投資費用。
- reason: f1099int.pdf Box 5: "This amount is included in box 1. Note: This amount is not deductible."；f1099div.pdf Box 6: "This amount is included in box 1a." 已含在列入的金額中，不另行扣除。
- routes_to: none

### `k1_investment_income_information`
- description: Schedule K-1 (Form 1065) box 20 code A／B、Schedule K-1 (Form 1120-S) box 17 code A 的投資收入與投資費用（用於投資利息費用扣除限額）。
- reason: i1065sk1.pdf Box 20 Code A: "Investment income. Report this amount on Form 4952, Part II, line 4a."；Code B: "Report this amount on Form 4952, Part II, line 5."
- routes_to: form_4952

### `k1_net_investment_income_adjustment`
- description: Schedule K-1 (Form 1041) box 14 code H、Schedule K-1 (Form 1120-S) box 17 code U 的淨投資收入稅調整資訊。
- reason: i1041sk1.pdf Code H: "Enter this amount on line 7 of Form 8960, as applicable."
- routes_to: form_8960

### `k1_self_charged_interest`
- description: 合夥或 S 公司的自付利息（self-charged interest）收入或費用在被動活動規則下的重新分類。
- reason: i1065sk1.pdf: "Self-charged interest. The partnership will report any self-charged interest income or expense that resulted from loans ... The self-charged interest rules ..."（依 Form 8582 被動活動規則處理）
- routes_to: form_8582

### `k1_other_portfolio_income`
- description: Schedule K-1 (Form 1065) box 11 code A、Schedule K-1 (Form 1120-S) box 10 code A 的其他投資組合收入，以及 Schedule K-1 (Form 1041) box 5 的其他投資組合與非營業收入（不含利息與一般股利）。
- reason: i1065sk1.pdf Box 11 Code A: "The partnership will report portfolio income other than interest, ordinary dividend, royalty, and capital gain (loss) income"；i1041sk1.pdf Box 5: "royalties, annuities, and other income ... which isn't included in box 1, 2a, ..."
- routes_to: schedule_e / schedule_1（依實體附表）

## 5. result_fields

### `line_1_interest_payer_rows`
- type: `array<object{row_type: string, label: string, amount: number, buyer_ssn: string|null, buyer_address: string|null}>`
- depends_on: raw_inputs: `interest_income_entries`, `interest_without_form_entries`, `schedule_k1_entries`；derived_objects: `interest_entry_listed_amounts`, `line_1_subtotal`, `interest_nominee_total`, `accrued_interest_total`, `oid_adjustment_total`, `abp_adjustment_total`；result_fields: —；irs_constants: —；external_dependencies: —
- formula:

  依下列順序輸出各列，amount 依 C-6 輸出：(1) interest_without_form_entries 中 is_seller_financed_residence 為 true 的每一筆，依輸入順序：row_type="seller_financed_mortgage"，label=payer_name，amount=amount，buyer_ssn=buyer_ssn，buyer_address=buyer_address。(2) interest_income_entries 的每一筆，依輸入順序：row_type="payer"，label=payer_name，amount=interest_entry_listed_amounts 的對應值，buyer_ssn=null，buyer_address=null。(3) schedule_k1_entries 中 interest_income（null 以 0 計）> 0 的每一筆，依輸入順序：row_type="payer"，label=entity_name，amount=interest_income，buyer_ssn=null，buyer_address=null。(4) interest_without_form_entries 中 is_seller_financed_residence 不為 true 的每一筆，依輸入順序：row_type="payer"，label=payer_name，amount=amount，buyer_ssn=null，buyer_address=null。(5) interest_nominee_total、accrued_interest_total、oid_adjustment_total、abp_adjustment_total 至少一個 > 0 時，輸出 row_type="subtotal"，label="Subtotal"，amount=line_1_subtotal，買方欄 null；接著依序對 interest_nominee_total（label "Nominee Distribution"）、accrued_interest_total（label "Accrued Interest"）、oid_adjustment_total（label "OID Adjustment"）、abp_adjustment_total（label "ABP Adjustment"）中 > 0 者各輸出一列 row_type="adjustment"，amount=該值的負數，買方欄 null。四個都為 0 時不輸出 subtotal 與 adjustment 列。沒有任何列時輸出 []。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 1: "List name of payer. If any interest is from a seller-financed mortgage and the buyer used the property as a personal residence, see the instructions and list this interest first. Also, show that buyer's social security number and address"; Instructions for Schedule B, Nominees: "Under your last entry on line 1, put a subtotal of all interest listed on line 1. Below this subtotal, enter 'Nominee Distribution' and show the total interest you received as a nominee."；i1041sk1.pdf Box 1: "This amount is reported on ... Schedule B (Form 1040), Part I, line 1, if applicable."

### `line_2_interest_total`
- type: `number`
- depends_on: raw_inputs: —；derived_objects: `line_1_subtotal`, `interest_nominee_total`, `accrued_interest_total`, `oid_adjustment_total`, `abp_adjustment_total`；result_fields: —；irs_constants: —；external_dependencies: —
- formula:

  line_2_interest_total = line_1_subtotal − interest_nominee_total − accrued_interest_total − oid_adjustment_total − abp_adjustment_total。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 2: "Add the amounts on line 1"; Instructions for Schedule B, Nominees: "Subtract this amount from the subtotal and enter the result on line 2."

### `line_3_excludable_savings_bond_interest`
- type: `number`
- depends_on: raw_inputs: —；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: `form_8815.line_14`
- formula:

  line_3_excludable_savings_bond_interest = form_8815.line_14。

- provenance: `external_dependency`
- citation: f1040sb--2025.pdf Line 3: "Excludable interest on series EE and I U.S. savings bonds issued after 1989. Attach Form 8815"
- expected_schema: `{"form_8815.line_14": {"type": "number", "description": "Form 8815 line 14 Excludable savings bond interest，非負金額"}}`
- placeholder_default: 0
- placeholder_rationale: Form 8815 模組尚未接上時不主張排除額，Line 4 不會少算，不會讓納稅人少報稅。

### `line_4_taxable_interest`
- type: `number`
- depends_on: raw_inputs: —；derived_objects: —；result_fields: `line_2_interest_total`, `line_3_excludable_savings_bond_interest`；irs_constants: —；external_dependencies: —
- formula:

  line_4_taxable_interest = line_2_interest_total − line_3_excludable_savings_bond_interest。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 4: "Subtract line 3 from line 2. Enter the result here and on Form 1040 or 1040-SR, line 2b"

### `line_5_dividend_payer_rows`
- type: `array<object{row_type: string, label: string, amount: number}>`
- depends_on: raw_inputs: `ordinary_dividend_entries`, `schedule_k1_entries`；derived_objects: `dividend_subtotal`, `dividend_nominee_total`, `k1_dividend_listed_amounts`；result_fields: —；irs_constants: —；external_dependencies: —
- formula:

  依下列順序輸出各列，amount 依 C-6 輸出：(1) ordinary_dividend_entries 的每一筆，依輸入順序：row_type="payer"，label=payer_name，amount=box1a_ordinary_dividends（null 以 0 計）。(2) schedule_k1_entries 的每一筆中，k1_dividend_listed_amounts 對應值 > 0 者，依輸入順序：row_type="payer"，label=entity_name，amount=k1_dividend_listed_amounts 的對應值。(3) dividend_nominee_total > 0 時，輸出 row_type="subtotal"，label="Subtotal"，amount=dividend_subtotal；再輸出 row_type="adjustment"，label="Nominee Distribution"，amount=dividend_nominee_total 的負數。dividend_nominee_total 為 0 時不輸出這兩列。沒有任何列時輸出 []。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 5: "List name of payer"; Note: "If you received a Form 1099-DIV or substitute statement from a brokerage firm, list the firm's name as the payer and enter the ordinary dividends shown on that form."; Instructions for Schedule B Part II Nominees: "Under your last entry on line 5, put a subtotal of all ordinary dividends listed on line 5. Below this subtotal, enter 'Nominee Distribution'"；i1065sk1.pdf Box 6a: "Report ordinary dividends on Form 1040 or 1040-SR, line 3b. ... Don't include the amount attributable to PTEP in your annual PTEP accounts on Form 1040 or 1040-SR, line 3b."；i1120ssk.pdf Box 5a: "Report ordinary dividends on Form 1040 or 1040-SR, line 3b. The amount in box 5a may be attributable to previously taxed earnings and profits (PTEP) ... You will need to determine the amount of the ordinary dividends that are attributable to PTEP"；i1041sk1.pdf Box 2a: "This amount is reported on line 3b of Form 1040 or 1040-SR and Schedule B (Form 1040), Part II, line 5, if applicable."

### `line_6_ordinary_dividends`
- type: `number`
- depends_on: raw_inputs: —；derived_objects: `dividend_subtotal`, `dividend_nominee_total`；result_fields: —；irs_constants: —；external_dependencies: —
- formula:

  line_6_ordinary_dividends = dividend_subtotal − dividend_nominee_total。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 6: "Add the amounts on line 5. Enter the total here and on Form 1040 or 1040-SR, line 3b"; Instructions for Schedule B Part II Nominees: "Subtract this amount from the subtotal and enter the result on line 6."

### `line_7a_q1_foreign_account`
- type: `string`
- depends_on: raw_inputs: `has_foreign_financial_account`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- formula:

  has_foreign_financial_account 為 true 時輸出 "Yes"，否則輸出 "No"。

- provenance: `cited`
- citation: Instructions for Schedule B Line 7a—Question 1: "Check the 'Yes' box if at any time during 2025 you had a financial interest in or signature authority over a financial account located in a foreign country. ... Check the 'Yes' box even if you aren't required to file FinCEN Form 114."

### `line_7a_q2_fbar_required`
- type: `string|null`
- depends_on: raw_inputs: `fbar_filing_required`；derived_objects: —；result_fields: `line_7a_q1_foreign_account`；irs_constants: —；external_dependencies: —
- formula:

  line_7a_q1_foreign_account 為 "Yes" 時：fbar_filing_required 為 true 輸出 "Yes"，否則輸出 "No"。line_7a_q1_foreign_account 為 "No" 時輸出 null（不作答）。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 7a: "If 'Yes,' are you required to file FinCEN Form 114 ... to report that financial interest or signature authority?"; Instructions Line 7a—Question 2: "Check the 'Yes' box if you are required to file the form. Check the 'No' box if you aren't required to file the form."

### `line_7b_fbar_countries`
- type: `array<string>`
- depends_on: raw_inputs: `fbar_foreign_countries`；derived_objects: —；result_fields: `line_7a_q2_fbar_required`；irs_constants: —；external_dependencies: —
- formula:

  line_7a_q2_fbar_required 為 "Yes" 時，輸出 fbar_foreign_countries 每個元素去除前後空白後的值，依輸入順序，相同字串只保留第一次出現者；否則輸出 []。

- provenance: `cited`
- citation: Instructions for Schedule B Line 7b: "If you are required to file FinCEN Form 114, list the name(s) of the foreign country or countries in the space provided on line 7b."

### `line_8_foreign_trust`
- type: `string`
- depends_on: raw_inputs: `foreign_trust_distribution_or_grantor_or_transferor`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- formula:

  foreign_trust_distribution_or_grantor_or_transferor 為 true 時輸出 "Yes"，否則輸出 "No"。

- provenance: `cited`
- citation: f1040sb--2025.pdf Line 8: "During 2025, did you receive a distribution from, or were you the grantor of, or transferor to, a foreign trust? If 'Yes,' you may have to file Form 3520."

## 6. validations

### `NEGATIVE_AMOUNT`
- severity: `blocking`
- condition:

  下列任一金額 < 0（null 不觸發）：interest_income_entries[i] 的 int_box1_interest_income、int_box3_savings_bond_treasury_interest、int_box10_market_discount、int_box11_bond_premium、int_box12_treasury_bond_premium、oid_box1_original_issue_discount、oid_box2_other_periodic_interest、oid_box5_market_discount、oid_box6_acquisition_premium、oid_box10_bond_premium、nominee_amount、accrued_interest_paid、taxpayer_abp_adjustment、taxpayer_oid_adjustment（oid_box8_treasury_oid 可為負，不檢查）；interest_without_form_entries[i].amount；ordinary_dividend_entries[i] 的 box1a_ordinary_dividends、nominee_amount；schedule_k1_entries[i] 的 interest_income、ordinary_dividends、ptep_dividend_amount。每個違規屬性以路徑 id 各報一次。

- depends_on: raw_inputs: `interest_income_entries`, `interest_without_form_entries`, `ordinary_dividend_entries`, `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `INVALID_INTEREST_FORM_TYPE`
- severity: `blocking`
- condition:

  interest_income_entries[i].form_type 去除前後空白後，以區分大小寫的完全比對，既不等於 "1099-INT" 也不等於 "1099-OID"（例如 "1099-int"、"1099 INT"、"INT" 都觸發）。

- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `INTEREST_BOX_FORM_MISMATCH`
- severity: `blocking`
- condition:

  interest_income_entries[i].form_type 為 "1099-INT"，且 oid_box1_original_issue_discount、oid_box2_other_periodic_interest、oid_box5_market_discount、oid_box6_acquisition_premium、oid_box8_treasury_oid、oid_box10_bond_premium、taxpayer_oid_adjustment 任一不為 null 且不為 0，或 oid_box2_is_tax_exempt 為 true；或 form_type 為 "1099-OID"，且 int_box1_interest_income、int_box3_savings_bond_treasury_interest、int_box10_market_discount、int_box11_bond_premium、int_box12_treasury_bond_premium 任一不為 null 且不為 0。

- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `INVALID_K1_FORM_TYPE`
- severity: `blocking`
- condition:

  schedule_k1_entries[i].k1_form 去除前後空白後，以區分大小寫的完全比對，不等於 "1065"、"1120-S"、"1041" 任一個（例如 "1120S"、"1120-s"、"K-1" 都觸發）。以 schedule_k1_entries[i].k1_form 為 id 報告。

- depends_on: raw_inputs: `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `ENTRY_REDUCTIONS_EXCEED_INTEREST`
- severity: `blocking`
- condition:

  對 interest_income_entries 的第 i 筆：nominee_amount（null 以 0 計）+ accrued_interest_paid（null 以 0 計）+ interest_entry_oid_adjustments 的第 i 個值 + interest_entry_abp_adjustments 的第 i 個值 > interest_entry_listed_amounts 的第 i 個值。

- depends_on: raw_inputs: `interest_income_entries`；derived_objects: `interest_entry_oid_adjustments`, `interest_entry_abp_adjustments`, `interest_entry_listed_amounts`；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `OID_ADJUSTMENT_EXCEEDS_OID`
- severity: `blocking`
- condition:

  interest_income_entries[i].form_type 為 "1099-OID"，且 interest_entry_oid_adjustments 的第 i 個值 > max(0, oid_box1_original_issue_discount + oid_box8_treasury_oid)（null 以 0 計）。

- depends_on: raw_inputs: `interest_income_entries`；derived_objects: `interest_entry_oid_adjustments`；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `TAXPAYER_COMPUTED_ADJUSTMENT`
- severity: `warning`
- condition:

  任一 interest_income_entries[i] 的 taxpayer_abp_adjustment > 0 或 taxpayer_oid_adjustment > 0。提示：只有付款人申報總額時才可在本表減少；付款人已申報抵減後淨額的債券不得再減。

- depends_on: raw_inputs: `interest_income_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: Instructions for Schedule B, Amortizable bond premium: "However, if the payer reported to you a net amount of interest income on the bond reflecting the offset of the gross amount of interest income by the amortizable bond premium, no reduction of the amount of interest income reported to you by the payer is permitted on Schedule B for the bond."；OID 段落同樣規定 acquisition premium。

### `BOND_PREMIUM_EXCEEDS_INTEREST`
- severity: `warning`
- condition:

  bond_premium_excess_total > 0。提示：超過利息的溢價攤銷未在本表扣減，請另依 Regulations section 1.171-2(a)(4) 處理。

- depends_on: raw_inputs: —；derived_objects: `bond_premium_excess_total`；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: f1099int.pdf Box 11: "If the amount in box 11 is greater than the amount of interest paid on the covered security, see Regulations section 1.171-2(a)(4)."

### `TIPS_DEFLATION_EXCEEDS_INTEREST`
- severity: `warning`
- condition:

  tips_deflation_excess_total > 0。提示：1099-OID box 8 的通縮調整超過同一筆利息與 OID 的部分未在本表扣減。

- depends_on: raw_inputs: —；derived_objects: `tips_deflation_excess_total`；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `LINE_3_EXCEEDS_LINE_2`
- severity: `blocking`
- condition:

  line_3_excludable_savings_bond_interest > line_2_interest_total。

- depends_on: raw_inputs: —；derived_objects: —；result_fields: `line_2_interest_total`, `line_3_excludable_savings_bond_interest`；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `NEGATIVE_FORM_8815_EXCLUSION`
- severity: `blocking`
- condition:

  form_8815.line_14 < 0。

- depends_on: raw_inputs: —；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: `form_8815.line_14`
- provenance: `pretrained_knowledge`

### `DIVIDEND_NOMINEE_EXCEEDS_AMOUNT`
- severity: `blocking`
- condition:

  ordinary_dividend_entries[i].nominee_amount > ordinary_dividend_entries[i].box1a_ordinary_dividends（box1a_ordinary_dividends 為 null 時以 0 計；nominee_amount 為 null 不觸發）。

- depends_on: raw_inputs: `ordinary_dividend_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `K1_PTEP_EXCEEDS_DIVIDENDS`
- severity: `blocking`
- condition:

  schedule_k1_entries[i].ptep_dividend_amount > schedule_k1_entries[i].ordinary_dividends（ordinary_dividends 為 null 時以 0 計；ptep_dividend_amount 為 null 不觸發）。以 schedule_k1_entries[i].ptep_dividend_amount 為 id 報告。

- depends_on: raw_inputs: `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `K1_PTEP_DIVIDEND_EXCLUDED`
- severity: `warning`
- condition:

  任一 schedule_k1_entries[i].ptep_dividend_amount > 0。提示：已從該 K-1 的一般股利排除 PTEP 金額，請確認金額依 Schedule K-3 Part V 或自己的 PTEP 帳戶判定。以 schedule_k1_entries[i].ptep_dividend_amount 為 id 報告。

- depends_on: raw_inputs: `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: i1065sk1.pdf Box 6a: "Use Schedule K-3, Part V, to determine your share of distributions by foreign corporations to the partnership that are attributable to PTEP in your annual PTEP accounts"；i1120ssk.pdf Box 5a: "You will need to determine the amount of the ordinary dividends that are attributable to PTEP in your annual PTEP accounts."

### `K1_PTEP_ON_ESTATE_TRUST_K1`
- severity: `warning`
- condition:

  schedule_k1_entries[i].k1_form 去除前後空白後為 "1041"，且 ptep_dividend_amount > 0。提示：Schedule K-1 (Form 1041) 的說明沒有 PTEP 排除，請確認。以 schedule_k1_entries[i].ptep_dividend_amount 為 id 報告。

- depends_on: raw_inputs: `schedule_k1_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `SELLER_FINANCED_BUYER_INFO_MISSING`
- severity: `warning`
- condition:

  interest_without_form_entries[i].is_seller_financed_residence 為 true，且 buyer_ssn 或 buyer_address 為 null。提示：未列出買方姓名、地址與 SSN 可能被罰 $50。

- depends_on: raw_inputs: `interest_without_form_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: Instructions for Schedule B, Seller-financed mortgages: "Be sure to show the buyer's name, address, and SSN. ... If you don't show the buyer's name, address, and SSN, or let the buyer know your SSN, you may have to pay a $50 penalty."

### `FBAR_WITHOUT_FOREIGN_ACCOUNT`
- severity: `blocking`
- condition:

  fbar_filing_required 為 true 且 has_foreign_financial_account 不為 true。

- depends_on: raw_inputs: `fbar_filing_required`, `has_foreign_financial_account`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: f1040sb--2025.pdf Line 7a: "If 'Yes,' are you required to file FinCEN Form 114 ... to report that financial interest or signature authority?"（第 2 題以第 1 題為「是」為前提）

### `FBAR_COUNTRIES_MISSING`
- severity: `blocking`
- condition:

  line_7a_q2_fbar_required 為 "Yes" 且 line_7b_fbar_countries 為 []。

- depends_on: raw_inputs: —；derived_objects: —；result_fields: `line_7a_q2_fbar_required`, `line_7b_fbar_countries`；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: Instructions for Schedule B Line 7b: "If you are required to file FinCEN Form 114, list the name(s) of the foreign country or countries in the space provided on line 7b."

### `FBAR_COUNTRIES_WITHOUT_REQUIREMENT`
- severity: `warning`
- condition:

  fbar_foreign_countries 不為 [] 且 line_7a_q2_fbar_required 不為 "Yes"。提示：不需申報 FinCEN Form 114 時，所列國家不會填入表上。

- depends_on: raw_inputs: `fbar_foreign_countries`；derived_objects: —；result_fields: `line_7a_q2_fbar_required`；irs_constants: —；external_dependencies: —
- provenance: `cited`
- citation: f1040sb--2025.pdf Line 7b: "If you are required to file FinCEN Form 114, list the name(s) of the foreign country(-ies) where the financial account(s) is (are) located"

### `POSSIBLE_DUPLICATE_INTEREST_ENTRY`
- severity: `warning`
- condition:

  interest_income_entries 中有兩筆 i < j，form_type 相同、payer_name 去除前後空白並轉小寫後相同、account_number 都不為 null 且去除前後空白後相同、且 interest_entry_gross_amounts 的第 i 與第 j 個值相同。以 interest_income_entries[j] 為 id 報告。

- depends_on: raw_inputs: `interest_income_entries`；derived_objects: `interest_entry_gross_amounts`；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

### `POSSIBLE_DUPLICATE_DIVIDEND_ENTRY`
- severity: `warning`
- condition:

  ordinary_dividend_entries 中有兩筆 i < j，payer_name 去除前後空白並轉小寫後相同、account_number 都不為 null 且去除前後空白後相同、且 box1a_ordinary_dividends 相同（null 以 0 計）。以 ordinary_dividend_entries[j] 為 id 報告。

- depends_on: raw_inputs: `ordinary_dividend_entries`；derived_objects: —；result_fields: —；irs_constants: —；external_dependencies: —
- provenance: `pretrained_knowledge`

## 7. example_cases

### `EX-001`：賣方融資、1099-INT 與 1099-OID 各種扣減、Form 8815 排除、股利名義收款、需申報 FBAR

```json
{
  "inputs": {
    "taxpayer_name": "Alex Chen",
    "taxpayer_ssn": "123-45-6789",
    "tax_year": 2025,
    "interest_income_entries": [
      {
        "payer_name": "First Bank",
        "form_type": "1099-INT",
        "account_number": "1001",
        "int_box1_interest_income": "800.00",
        "int_box3_savings_bond_treasury_interest": "300.00",
        "int_box10_market_discount": "50.00",
        "int_box11_bond_premium": "20.00",
        "int_box12_treasury_bond_premium": null,
        "oid_box1_original_issue_discount": null,
        "oid_box2_other_periodic_interest": null,
        "oid_box2_is_tax_exempt": null,
        "oid_box5_market_discount": null,
        "oid_box6_acquisition_premium": null,
        "oid_box8_treasury_oid": null,
        "oid_box10_bond_premium": null,
        "nominee_amount": "100.00",
        "accrued_interest_paid": null,
        "taxpayer_abp_adjustment": null,
        "taxpayer_oid_adjustment": null
      },
      {
        "payer_name": "Big Brokerage",
        "form_type": "1099-OID",
        "account_number": "2002",
        "int_box1_interest_income": null,
        "int_box3_savings_bond_treasury_interest": null,
        "int_box10_market_discount": null,
        "int_box11_bond_premium": null,
        "int_box12_treasury_bond_premium": null,
        "oid_box1_original_issue_discount": "400.00",
        "oid_box2_other_periodic_interest": "200.00",
        "oid_box2_is_tax_exempt": false,
        "oid_box5_market_discount": null,
        "oid_box6_acquisition_premium": "30.00",
        "oid_box8_treasury_oid": null,
        "oid_box10_bond_premium": "10.00",
        "nominee_amount": null,
        "accrued_interest_paid": "25.00",
        "taxpayer_abp_adjustment": null,
        "taxpayer_oid_adjustment": null
      }
    ],
    "interest_without_form_entries": [
      {
        "payer_name": "Pat Buyer",
        "amount": "1200.00",
        "is_seller_financed_residence": true,
        "buyer_ssn": "987-65-4321",
        "buyer_address": "10 Elm St, Springfield, IL 62701"
      },
      {
        "payer_name": "John Doe (private loan)",
        "amount": "60.00",
        "is_seller_financed_residence": false,
        "buyer_ssn": null,
        "buyer_address": null
      }
    ],
    "ordinary_dividend_entries": [
      {
        "payer_name": "Big Brokerage",
        "account_number": "2002",
        "box1a_ordinary_dividends": "2000.00",
        "nominee_amount": "300.00"
      },
      {
        "payer_name": "Index Fund Co",
        "account_number": "3003",
        "box1a_ordinary_dividends": "500.00",
        "nominee_amount": null
      }
    ],
    "has_foreign_financial_account": true,
    "fbar_filing_required": true,
    "fbar_foreign_countries": [
      "Japan"
    ],
    "foreign_trust_distribution_or_grantor_or_transferor": false,
    "schedule_k1_entries": []
  },
  "external_results": {
    "form_8815.line_14": "150.00"
  },
  "expected": {
    "derived_objects": {
      "interest_entry_gross_amounts": [
        "1150.00",
        "600.00"
      ],
      "interest_entry_listed_amounts": [
        "1150.00",
        "600.00"
      ],
      "tips_deflation_excess_total": "0.00",
      "interest_entry_abp_adjustments": [
        "20.00",
        "10.00"
      ],
      "bond_premium_excess_total": "0.00",
      "interest_entry_oid_adjustments": [
        "0.00",
        "30.00"
      ],
      "seller_financed_interest_total": "1200.00",
      "other_interest_without_form_total": "60.00",
      "line_1_subtotal": "3010.00",
      "interest_nominee_total": "100.00",
      "accrued_interest_total": "25.00",
      "oid_adjustment_total": "30.00",
      "abp_adjustment_total": "30.00",
      "dividend_subtotal": "2500.00",
      "dividend_nominee_total": "300.00",
      "part_iii_required": true,
      "schedule_b_required": true,
      "k1_interest_total": "0.00",
      "k1_dividend_listed_amounts": [],
      "k1_dividend_total": "0.00"
    },
    "result_fields": {
      "line_1_interest_payer_rows": [
        {
          "row_type": "seller_financed_mortgage",
          "label": "Pat Buyer",
          "amount": "1200.00",
          "buyer_ssn": "987-65-4321",
          "buyer_address": "10 Elm St, Springfield, IL 62701"
        },
        {
          "row_type": "payer",
          "label": "First Bank",
          "amount": "1150.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "payer",
          "label": "Big Brokerage",
          "amount": "600.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "payer",
          "label": "John Doe (private loan)",
          "amount": "60.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "subtotal",
          "label": "Subtotal",
          "amount": "3010.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "adjustment",
          "label": "Nominee Distribution",
          "amount": "-100.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "adjustment",
          "label": "Accrued Interest",
          "amount": "-25.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "adjustment",
          "label": "OID Adjustment",
          "amount": "-30.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "adjustment",
          "label": "ABP Adjustment",
          "amount": "-30.00",
          "buyer_ssn": null,
          "buyer_address": null
        }
      ],
      "line_2_interest_total": "2825.00",
      "line_3_excludable_savings_bond_interest": "150.00",
      "line_4_taxable_interest": "2675.00",
      "line_5_dividend_payer_rows": [
        {
          "row_type": "payer",
          "label": "Big Brokerage",
          "amount": "2000.00"
        },
        {
          "row_type": "payer",
          "label": "Index Fund Co",
          "amount": "500.00"
        },
        {
          "row_type": "subtotal",
          "label": "Subtotal",
          "amount": "2500.00"
        },
        {
          "row_type": "adjustment",
          "label": "Nominee Distribution",
          "amount": "-300.00"
        }
      ],
      "line_6_ordinary_dividends": "2200.00",
      "line_7a_q1_foreign_account": "Yes",
      "line_7a_q2_fbar_required": "Yes",
      "line_7b_fbar_countries": [
        "Japan"
      ],
      "line_8_foreign_trust": "No"
    }
  }
}
```

### `EX-002`：債券溢價超過利息、TIPS 通縮超過利息、外國信託

```json
{
  "inputs": {
    "taxpayer_name": "Jordan Lee",
    "taxpayer_ssn": "111-22-3333",
    "tax_year": 2025,
    "interest_income_entries": [
      {
        "payer_name": "Bond Broker",
        "form_type": "1099-INT",
        "account_number": "A-1",
        "int_box1_interest_income": "10.00",
        "int_box3_savings_bond_treasury_interest": null,
        "int_box10_market_discount": null,
        "int_box11_bond_premium": "15.00",
        "int_box12_treasury_bond_premium": null,
        "oid_box1_original_issue_discount": null,
        "oid_box2_other_periodic_interest": null,
        "oid_box2_is_tax_exempt": null,
        "oid_box5_market_discount": null,
        "oid_box6_acquisition_premium": null,
        "oid_box8_treasury_oid": null,
        "oid_box10_bond_premium": null,
        "nominee_amount": null,
        "accrued_interest_paid": null,
        "taxpayer_abp_adjustment": null,
        "taxpayer_oid_adjustment": null
      },
      {
        "payer_name": "Treasury Direct Broker",
        "form_type": "1099-OID",
        "account_number": "T-9",
        "int_box1_interest_income": null,
        "int_box3_savings_bond_treasury_interest": null,
        "int_box10_market_discount": null,
        "int_box11_bond_premium": null,
        "int_box12_treasury_bond_premium": null,
        "oid_box1_original_issue_discount": null,
        "oid_box2_other_periodic_interest": "25.00",
        "oid_box2_is_tax_exempt": false,
        "oid_box5_market_discount": null,
        "oid_box6_acquisition_premium": null,
        "oid_box8_treasury_oid": "-40.00",
        "oid_box10_bond_premium": null,
        "nominee_amount": null,
        "accrued_interest_paid": null,
        "taxpayer_abp_adjustment": null,
        "taxpayer_oid_adjustment": null
      }
    ],
    "interest_without_form_entries": [],
    "ordinary_dividend_entries": [],
    "has_foreign_financial_account": false,
    "fbar_filing_required": false,
    "fbar_foreign_countries": [],
    "foreign_trust_distribution_or_grantor_or_transferor": true,
    "schedule_k1_entries": []
  },
  "external_results": null,
  "expected": {
    "derived_objects": {
      "interest_entry_gross_amounts": [
        "10.00",
        "-15.00"
      ],
      "interest_entry_listed_amounts": [
        "10.00",
        "0.00"
      ],
      "tips_deflation_excess_total": "15.00",
      "interest_entry_abp_adjustments": [
        "10.00",
        "0.00"
      ],
      "bond_premium_excess_total": "5.00",
      "interest_entry_oid_adjustments": [
        "0.00",
        "0.00"
      ],
      "seller_financed_interest_total": "0.00",
      "other_interest_without_form_total": "0.00",
      "line_1_subtotal": "10.00",
      "interest_nominee_total": "0.00",
      "accrued_interest_total": "0.00",
      "oid_adjustment_total": "0.00",
      "abp_adjustment_total": "10.00",
      "dividend_subtotal": "0.00",
      "dividend_nominee_total": "0.00",
      "part_iii_required": true,
      "schedule_b_required": true,
      "k1_interest_total": "0.00",
      "k1_dividend_listed_amounts": [],
      "k1_dividend_total": "0.00"
    },
    "result_fields": {
      "line_1_interest_payer_rows": [
        {
          "row_type": "payer",
          "label": "Bond Broker",
          "amount": "10.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "payer",
          "label": "Treasury Direct Broker",
          "amount": "0.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "subtotal",
          "label": "Subtotal",
          "amount": "10.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "adjustment",
          "label": "ABP Adjustment",
          "amount": "-10.00",
          "buyer_ssn": null,
          "buyer_address": null
        }
      ],
      "line_2_interest_total": "0.00",
      "line_3_excludable_savings_bond_interest": "0.00",
      "line_4_taxable_interest": "0.00",
      "line_5_dividend_payer_rows": [],
      "line_6_ordinary_dividends": "0.00",
      "line_7a_q1_foreign_account": "No",
      "line_7a_q2_fbar_required": null,
      "line_7b_fbar_countries": [],
      "line_8_foreign_trust": "Yes"
    }
  }
}
```

### `EX-003`：合夥、S 公司、信託 Schedule K-1 的利息與股利（含 PTEP 排除）

```json
{
  "inputs": {
    "taxpayer_name": "Morgan Diaz",
    "taxpayer_ssn": "222-33-4444",
    "tax_year": 2025,
    "interest_income_entries": [],
    "interest_without_form_entries": [],
    "ordinary_dividend_entries": [],
    "schedule_k1_entries": [
      {
        "entity_name": "Maple Partners LP",
        "k1_form": "1065",
        "entity_ein": "12-3456789",
        "interest_income": "400.00",
        "ordinary_dividends": "1000.00",
        "ptep_dividend_amount": "200.00"
      },
      {
        "entity_name": "Oak Holdings Inc",
        "k1_form": "1120-S",
        "entity_ein": "23-4567890",
        "interest_income": null,
        "ordinary_dividends": "300.00",
        "ptep_dividend_amount": null
      },
      {
        "entity_name": "Smith Family Trust",
        "k1_form": "1041",
        "entity_ein": "34-5678901",
        "interest_income": "250.00",
        "ordinary_dividends": "150.00",
        "ptep_dividend_amount": null
      }
    ],
    "has_foreign_financial_account": false,
    "fbar_filing_required": false,
    "fbar_foreign_countries": [],
    "foreign_trust_distribution_or_grantor_or_transferor": false
  },
  "external_results": null,
  "expected": {
    "derived_objects": {
      "interest_entry_gross_amounts": [],
      "interest_entry_listed_amounts": [],
      "tips_deflation_excess_total": "0.00",
      "interest_entry_abp_adjustments": [],
      "bond_premium_excess_total": "0.00",
      "interest_entry_oid_adjustments": [],
      "seller_financed_interest_total": "0.00",
      "other_interest_without_form_total": "0.00",
      "line_1_subtotal": "650.00",
      "interest_nominee_total": "0.00",
      "accrued_interest_total": "0.00",
      "oid_adjustment_total": "0.00",
      "abp_adjustment_total": "0.00",
      "dividend_subtotal": "1250.00",
      "dividend_nominee_total": "0.00",
      "part_iii_required": false,
      "schedule_b_required": false,
      "k1_interest_total": "650.00",
      "k1_dividend_listed_amounts": [
        "800.00",
        "300.00",
        "150.00"
      ],
      "k1_dividend_total": "1250.00"
    },
    "result_fields": {
      "line_1_interest_payer_rows": [
        {
          "row_type": "payer",
          "label": "Maple Partners LP",
          "amount": "400.00",
          "buyer_ssn": null,
          "buyer_address": null
        },
        {
          "row_type": "payer",
          "label": "Smith Family Trust",
          "amount": "250.00",
          "buyer_ssn": null,
          "buyer_address": null
        }
      ],
      "line_2_interest_total": "650.00",
      "line_3_excludable_savings_bond_interest": "0.00",
      "line_4_taxable_interest": "650.00",
      "line_5_dividend_payer_rows": [
        {
          "row_type": "payer",
          "label": "Maple Partners LP",
          "amount": "800.00"
        },
        {
          "row_type": "payer",
          "label": "Oak Holdings Inc",
          "amount": "300.00"
        },
        {
          "row_type": "payer",
          "label": "Smith Family Trust",
          "amount": "150.00"
        }
      ],
      "line_6_ordinary_dividends": "1250.00",
      "line_7a_q1_foreign_account": "No",
      "line_7a_q2_fbar_required": null,
      "line_7b_fbar_countries": [],
      "line_8_foreign_trust": "No"
    }
  }
}
```

## 8. constants

完整常數表在 `constants_v1.md`。

| id | value | applicable_tax_year | provenance | citation |
|---|---|---|---|---|
| `SCHEDULE_B_INCOME_THRESHOLD` | 1500 | 2025 | cited | f1040sb--2025.pdf: "Note: If line 4 is over $1,500, you must complete Part III." / "You must complete this part if you (a) had over $1,500 of taxable interest or ordinary dividends"; Instructions for Schedule B (Form 1040) (2025) _ Internal Revenue Service.pdf: "You had over $1,500 of taxable interest or ordinary dividends." |
