"""流水線變更紀錄（Changelog）的核心資料存取與驗證模組。

本模組負責維護 `changelog/<schedule>.jsonl` 檔案：
- 只能往後追加（Append-only），不可竄改歷史紀錄。
- 自動蓋上時間戳（ISO 8601）與唯一的遞增序號（seq）。
- 嚴格校驗每次提交變更的欄位結構與關聯 Finding ID。
"""
import datetime
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 允許記錄變更的角色名單
ACTORS = ["doc-agent", "coder-agent", "test-agent", "verify-agent", "orchestrator", "user"]
# 單一變更項目允許的所有 key
ITEM_KEYS = {"files", "ids", "change", "reason", "finding", "citation"}


def log_path(schedule: str) -> str:
    """取得指定稅表的 changelog JSONL 檔案絕對路徑。
    
    例如 schedule="schedule_b" -> ".../pipeline_automation_test/changelog/schedule_b.jsonl"
    """
    return os.path.join(ROOT, "changelog", f"{schedule}.jsonl")


def read_changelog(schedule: str) -> list[dict]:
    """讀取並回傳指定稅表的所有變更紀錄。
    
    逐行讀取 JSONL 檔案並反序列化為 dict 列表；若檔案不存在則回傳空列表 []。
    """
    path = log_path(schedule)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def check_item(n: int, item: dict) -> list[str]:
    """檢驗單筆變更項目（item）的格式與必填欄位是否合法。
    
    檢查項目包含：
    1. 是否為 dict 物件，且無未知的 key。
    2. files 與 ids 必須是字串列表，且 files 不得為空。
    3. change（改了什麼）與 reason（為什麼改）為必填非空字串。
    4. finding 若有填寫，格式必須符合 'F-001' 等正規格式（或 null）。
    5. citation（引用來源）若有填寫，必須為非空字串。
    
    回傳：錯誤訊息字串列表（若完全合格則回傳 []）。
    """
    if not isinstance(item, dict):
        return [f"item {n}: must be an object"]
    errors = [f"item {n}: unknown key '{k}'" for k in item if k not in ITEM_KEYS]
    
    for key in ("files", "ids"):
        value = item.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
            errors.append(f"item {n}: '{key}' must be a list of non-empty strings")
    if not item.get("files"):
        errors.append(f"item {n}: 'files' is required")
    for key in ("change", "reason"):
        if not isinstance(item.get(key), str) or not item[key].strip():
            errors.append(f"item {n}: '{key}' is required")
    finding = item.get("finding")
    if finding is not None and not (isinstance(finding, str) and re.fullmatch(r"F-\d{3,}", finding)):
        errors.append(f"item {n}: 'finding' must look like \"F-003\" or be JSON null (not the string \"null\")")
    citation = item.get("citation")
    if citation is not None and (not isinstance(citation, str) or not citation.strip()):
        errors.append(f"item {n}: 'citation' must be a non-empty string or null")
    return errors


def append_entries(schedule: str, actor: str, round_num: int, items: list[dict]) -> tuple[int, int]:
    """驗證並將一批變更紀錄「追加（Append）」寫入 changelog。
    
    運作流程：
    1. 先全面檢驗 items 列表內所有項目的格式（若有錯立即拋出 ValueError，不寫入任何資料）。
    2. 自動抓取當前系統時間（ISO 格式）。
    3. 讀取現有紀錄筆數，自動計算並指派全域唯一的遞增序號（seq）。
    4. 組裝完整紀錄並以附加模式（"a"）寫入 JSONL 檔案。
    
    回傳：
        (first_seq, last_seq)：本次寫入的第一筆與最後一筆序號。
    """
    if not isinstance(items, list) or not items:
        raise ValueError("expected a non-empty JSON list, nothing written")

    # 批次驗證所有項目
    errors = [e for n, item in enumerate(items, 1) for e in check_item(n, item)]
    if errors:
        raise ValueError("nothing written:\n" + "\n".join(errors))

    # 自動蓋上時間戳記與接續序號
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    start = len(read_changelog(schedule)) + 1
    entries = [
        {
            "seq": start + n,
            "time": now,
            "actor": actor,
            "round": round_num,
            "files": item["files"],
            "ids": item.get("ids", []),
            "change": item["change"],
            "reason": item["reason"],
            "finding": item.get("finding"),
            "citation": item.get("citation"),
        }
        for n, item in enumerate(items)
    ]

    # 追加寫入檔案
    os.makedirs(os.path.dirname(log_path(schedule)), exist_ok=True)
    with open(log_path(schedule), "a", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries))

    return entries[0]["seq"], entries[-1]["seq"]
