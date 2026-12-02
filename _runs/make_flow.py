"""Draw the pipeline flowchart as SVG, then PDF + PNG via cairosvg."""
import sys
sys.path.insert(0, "/tmp/claude-1000/-home-wmlab-metaya-api-metaya-taxbot-taxbot-api-TaxRAG/e7bf1c07-ed06-4d71-8a7b-5760ece9963a/scratchpad/pylib")
import cairosvg
from xml.sax.saxutils import escape

W, H = 1780, 1090
INK, GRAY, LIGHT = "#141414", "#646464", "#b4b4b4"
FONT = "Microsoft JhengHei"
out = []


def text(x, y, s, size=13, weight="normal", fill=INK, anchor="middle", mono=False):
    fam = "Consolas, monospace" if mono else FONT
    out.append(f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" '
               f'fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')


def lines(cx, top, h, rows):
    """rows: list of (text, size, weight, fill). Vertically centred in [top, top+h]."""
    lh = [r[1] * 1.45 for r in rows]
    y = top + (h - sum(lh)) / 2
    for (s, size, weight, fill), l in zip(rows, lh):
        y += l
        text(cx, y - l * 0.28, s, size, weight, fill)


def box(x, y, w, h, title, sub=(), agent=False, dashed=False, rx=4):
    sw = 2.2 if agent else 1.1
    da = ' stroke-dasharray="5 4"' if dashed else ""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="#ffffff" stroke="{INK}" stroke-width="{sw}"{da}/>')
    rows = [(title, 15 if agent else 14, "bold", INK)] + [(s, 12, "normal", GRAY) for s in sub]
    lines(x + w / 2, y, h, rows)


def pill(cx, y, s):
    w = len(s) * 7.2 + 26
    out.append(f'<rect x="{cx - w/2}" y="{y}" width="{w}" height="24" rx="12" fill="#ffffff" stroke="{GRAY}" stroke-width="1"/>')
    text(cx, y + 16.5, s, 11.5, fill=GRAY)


def diamond(cx, cy, w, h, label, sub=None):
    pts = f"{cx},{cy-h/2} {cx+w/2},{cy} {cx},{cy+h/2} {cx-w/2},{cy}"
    out.append(f'<polygon points="{pts}" fill="#ffffff" stroke="{INK}" stroke-width="1.4"/>')
    rows = [(label, 14, "bold", INK)] + ([(sub, 11.5, "normal", GRAY)] if sub else [])
    lines(cx, cy - h / 2, h, rows)


def term(x, y, w, h, title, sub=()):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="#ffffff" stroke="{INK}" stroke-width="1.4"/>')
    lines(x + w / 2, y, h, [(title, 14, "bold", INK)] + [(s, 12, "normal", GRAY) for s in sub])


def doc(x, y, w, h, title, sub):
    # document shape: rect with wavy bottom
    out.append(f'<path d="M{x},{y} h{w} v{h-8} q{-w/4},12 {-w/2},0 t{-w/2},0 z" fill="#ffffff" stroke="{GRAY}" stroke-width="1.1"/>')
    lines(x + w / 2, y, h - 6, [(title, 13, "bold", INK), (sub, 11.5, "normal", GRAY)])


def path(d, label=None, lx=None, ly=None, anchor="middle", color=INK, dash=False):
    da = ' stroke-dasharray="5 4"' if dash else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.4" marker-end="url(#arr)"{da}/>')
    if label:
        text(lx, ly, label, 12, "bold", INK, anchor)


def band(x, y, w, h, label):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="none" stroke="{LIGHT}" stroke-width="1.2"/>')
    text(x + w - 14, y + 24, label, 13, "bold", GRAY, "end")


# ---------------- header ----------------
out.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
out.append('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>')

# ---------------- inputs ----------------
doc(40, 18, 190, 58, "IRS 來源文件", "sources/<schedule>/*.pdf")
doc(290, 18, 200, 58, "使用者決定", "decisions/<schedule>.md")
doc(640, 18, 250, 58, "輸入格式通則", "prompts/input_conventions.md")

# ---------------- round 1 ----------------
band(20, 104, 1740, 240, "第一輪：循序執行，一次只跑一個 agent")
Y1, H1 = 150, 110
box(40, Y1, 190, H1, "準備", ["state.py init", "extract_sources.py", "PDF → text/ + INDEX.txt"])
box(290, Y1, 200, H1, "doc-agent", ["schema_v1.json", "constants_v1.md"], agent=True)
box(550, Y1, 200, H1, "工具自動產生", ["draft_v1.md（給人看）", "interface.json（給 test）"], dashed=True)
box(810, Y1, 250, H1, "coder-agent 階段 A：計算", ["models · validators · calculators", "processors · tax_rules", "ambiguities.json"], agent=True)
box(1120, Y1, 230, H1, "coder-agent 階段 B：擷取", ["parsers/<schedule>.py", "（LLM parser）"], agent=True)
box(1410, Y1, 290, H1, "test-agent", ["只看來源文件 + interface.json", "獨立出題 → cases.json"], agent=True)
pill(390, 278, "關卡 check --stage doc")
pill(935, 278, "關卡 check --stage code")
pill(1235, 278, "關卡 parser 能 import")
pill(1555, 278, "關卡 check --stage tests")
text(40, 330, "關卡沒過 → 同一個 agent 修到通過才往下", 12, fill=GRAY, anchor="start")
ym = Y1 + H1 / 2
for a, b in [(230, 290), (490, 550), (750, 810), (1060, 1120), (1350, 1410)]:
    path(f"M{a},{ym} L{b-2},{ym}")
# inputs -> boxes
path(f"M135,76 L135,{Y1-2}")
path(f"M390,76 L390,{Y1-2}")
path(f"M700,76 L700,94 L460,94 L460,{Y1-2}", color=GRAY)
path(f"M860,76 L860,{Y1-2}", color=GRAY)

# ---------------- verify ----------------
band(420, 372, 1340, 222, "verify-agent：只診斷、不修改")
Y2, H2 = 414, 104
box(1400, Y2, 320, H2, "跑 check.py", ["草稿範例 + 獨立測試 + 覆蓋率", "example_run · test_run · coverage.json"])
box(1060, Y2, 290, H2, "每個沒過的欄位算三個值", ["T 測試預期　D 照草稿手算", "C 程式輸出"], agent=True)
box(700, Y2, 310, H2, "依原文裁決", ["code_bug · draft_bug · draft_gap · test_bug", "dispute · convention_gap · unresolved"], agent=True)
box(445, Y2, 205, H2, "寫出報告", ["round_n.json", "handoff_*.json（三份退件檔）"], agent=True)
pill(547, 544, "關卡 check --stage report")
path(f"M1555,302 L1555,{Y2-2}")
ym2 = Y2 + H2 / 2
for a, b in [(1400, 1350), (1060, 1010), (700, 650)]:
    path(f"M{a},{ym2} L{b+2},{ym2}")
path(f"M445,{ym2} L310,{ym2} L310,{628}")

# ---------------- status ----------------
DY = 680
diamond(310, DY, 170, 104, "status?")
# needs_user
path(f"M225,{DY} L100,{DY} L100,{758}", "needs_user", 160, DY - 8)
term(22, 760, 156, 70, "停下來", ["unresolved 交給使用者"])
# passed
path(f"M310,{DY+52} L310,{758}", "passed", 318, 748, "start")
box(185, 760, 250, 92, "交給使用者過目", ["dispute · convention_gap · notes", "untested_rules"])
box(185, 882, 250, 92, "查 _pending_dependencies.json", ["placeholder 換成真實呼叫", "相依的表重跑驗證"])
path("M310,852 L310,880")
path("M310,974 L310,1000")
term(250, 1002, 120, 44, "組裝")
# needs_fix
path(f"M395,{DY} L548,{DY}", "needs_fix", 470, DY - 8)

# ---------------- fix loop ----------------
band(500, 610, 1260, 460, "")
text(1000, 636, "needs_fix：上游優先，一輪只修一層", 13, "bold", GRAY, "start")
diamond(640, DY, 180, 104, "輪數 < 上限？", "上限預設 3")
path(f"M640,{DY+52} L640,{806}", "否", 650, 786, "start")
term(540, 808, 200, 70, "round_limit_reached", ["停下來交給使用者"])
path(f"M730,{DY} L788,{DY}", "是", 758, DY - 8)
box(790, DY - 42, 180, 84, "輪數 + 1", ["讀 next_fix_layer"])
# spine + lanes
L = {"draft": 712, "tests": 850, "code": 980}
path(f"M970,{DY} L1000,{DY} L1000,{L['code']} L1058,{L['code']}")
path(f"M1000,{L['draft']} L1058,{L['draft']}")
path(f"M1000,{L['tests']} L1058,{L['tests']}")
for k, y in L.items():
    text(1006, y - 8, k, 12, "bold", INK, "start", mono=True)
LH = 100
box(1060, L["draft"] - LH / 2, 200, LH, "doc-agent 退件修正", ["handoff_doc_agent.json", "revision + 1", "關卡 check --stage doc"], agent=True)
box(1290, L["draft"] - LH / 2, 190, LH, "test-agent 更新題目", ["只在 interface.json", "的欄位有變時"], agent=True)
box(1510, L["draft"] - LH / 2, 200, LH, "coder 階段 A 退件修正", ["關卡 check --stage code", "inputs 有變 → 重跑階段 B"], agent=True)
path(f"M1260,{L['draft']} L1288,{L['draft']}")
path(f"M1480,{L['draft']} L1508,{L['draft']}")
box(1060, L["tests"] - 40, 280, 80, "test-agent 退件修正", ["handoff_test_agent.json", "關卡 check --stage tests"], agent=True)
box(1060, L["code"] - 40, 280, 80, "coder-agent 退件修正", ["handoff_coder_agent.json（通常只需階段 A）", "關卡 check --stage code"], agent=True)
# bus back to verify
BX = 1738
out.append(f'<path d="M1710,{L["draft"]} L{BX},{L["draft"]} M1340,{L["tests"]} L{BX},{L["tests"]} M1340,{L["code"]} L{BX},{L["code"]} '
           f'M{BX},{L["code"]} L{BX},{576} L1690,{576}" fill="none" stroke="{INK}" stroke-width="1.4"/>')
path(f"M1690,576 L1690,{Y2+H2+2}")
text(BX - 8, 900, "回到 verify-agent", 12, "bold", INK, "end")
text(BX - 8, 917, "每輪重新診斷", 11.5, fill=GRAY, anchor="end")

# ---------------- legend ----------------
lx, ly = 1060, 1036
out.append(f'<rect x="{lx}" y="{ly}" width="28" height="16" rx="3" fill="#fff" stroke="{INK}" stroke-width="2.2"/>')
text(lx + 36, ly + 13, "LLM agent", 12, fill=GRAY, anchor="start")
out.append(f'<rect x="{lx+130}" y="{ly}" width="28" height="16" rx="3" fill="#fff" stroke="{INK}" stroke-width="1.1"/>')
text(lx + 166, ly + 13, "程式（確定性）", 12, fill=GRAY, anchor="start")
out.append(f'<rect x="{lx+290}" y="{ly}" width="40" height="16" rx="8" fill="#fff" stroke="{GRAY}" stroke-width="1"/>')
text(lx + 338, ly + 13, "關卡", 12, fill=GRAY, anchor="start")

svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">' + "".join(out) + "</svg>"
base = sys.argv[1]
open(base + ".svg", "w", encoding="utf-8").write(svg)
cairosvg.svg2pdf(bytestring=svg.encode(), write_to=base + ".pdf")
cairosvg.svg2png(bytestring=svg.encode(), write_to=base + ".png", scale=2)
print("ok", base)
