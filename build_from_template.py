# -*- coding: utf-8 -*-
"""按《抗体信息表》原结构生成检索结果：
- 以用户原表为模板，保留全部列宽/行高/合并/字体/边框；
- 一抗 7 行：用原表货号在三鹰官网站内检索，命中产品页后取 名称/宿主/货号/稀释比例；
- 二抗 2 行：碧云天官网站内检索货号（RGAR001 / RGAM001）；
- 额外一个「检索来源」工作表，记录每行的检索站点、实际查询词、产品页链接与差异。"""

import datetime
import re
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / "antibody_lookup"))

from app.sites import get_site                      # noqa: E402
from app.browser import browser, shutdown           # noqa: E402

SRC = Path(r"C:/Users/33797/Documents/WXWork/1688854544892837/Cache/File/2026-11/抗体信息表.xlsx")
OUT = Path(r"D:/code/查找抗体/抗体信息表_官网检索版.xlsx")

# 一抗：原表顺序与货号
PRIMARY = [
    ("PARD3", "66968-1-Ig"),
    ("MLCK", "21642-1-AP"),
    ("MLC", "26038-1-AP"),
    ("p-MLC", "29504-1-AP"),
    ("ZO-1", "21773-1-AP"),
    ("Occludin", "27260-1-AP"),
    ("GAPDH", "60004-1-Ig"),
]

# 二抗：原表记录（碧云天官网站内检索这些货号均无结果）
SECONDARY = [
    ("HRP-Goat anti Rabbit", "RGAR001"),
    ("HRP-Goat anti Mouse", "RGAM001"),
]

WB_RX = re.compile(r"^WB\s*[：:]?\s*(.+)$")


def parse_range(text: str):
    """从 "1:1000-1:6000" 解析出 (1000, 6000)；解析不了返回 None。"""
    s = str(text)
    m = re.search(r"1\s*[:：]\s*([\d,]+)\s*[-–]\s*(?:1\s*[:：]\s*)?([\d,]+)", s)
    if m:
        a = int(m.group(1).replace(",", ""))
        b = int(m.group(2).replace(",", ""))
        return (min(a, b), max(a, b))
    m2 = re.search(r"1\s*[:：]\s*([\d,]+)", s)
    if m2:
        v = int(m2.group(1).replace(",", ""))
        return (v, v)
    return None


def wb_dilution(dil: str | None) -> tuple[str | None, str | None]:
    """从“WB 1:xxx；IHC 1:yyy”串中取 WB 段；返回 (WB 段, 全部段落)。"""
    if not dil:
        return None, None
    parts = [p.strip() for p in str(dil).split("；") if p.strip()]
    wb = None
    for p in parts:
        m = WB_RX.match(p)
        if m:
            wb = m.group(1).strip()
            break
    return wb, "；".join(parts)


def search_ptg(cat: str):
    site = get_site("ptg")
    cands = site.search(cat)
    exact = [c for c in cands if c.catalog.upper() == cat.upper()]
    if not exact:
        return None
    cand = exact[0]
    d = site.detail(cand)
    raw = site.snapshot(cand)
    d["_url"] = cand.url
    d["_raw"] = raw
    return d


def probe_beyotime(cat: str):
    """碧云天站内检索货号，返回 (是否命中, 页面提示语)。"""
    url = f"https://www.beyotime.com/goods.do?method=search&q={cat}"
    try:
        _, text = browser().fetch(url, wait_ms=4000)
    except Exception as e:  # noqa: BLE001
        return False, f"检索异常：{e}"
    flat = re.sub(r"\s+", " ", text)
    if "没有搜索到" in flat:
        return False, "站内搜索无该货号"
    if cat in flat:
        return True, ""
    return False, "站内搜索未显示该货号"


def main():
    wb = openpyxl.load_workbook(SRC)
    ws = wb.active

    sources = []          # 检索来源记录
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    # ---------- 一抗 ----------
    for i, (target, cat) in enumerate(PRIMARY):
        row = 3 + i
        old_host = ws.cell(row=row, column=2).value
        old_dil = ws.cell(row=row, column=6).value
        d = search_ptg(cat)
        if not d:
            sources.append([row, target, "Proteintech", cat, "三鹰官网站内检索（按货号）",
                            cat, "", now, "未检索到该货号对应产品页", "未检索到"])
            continue
        wb_dil, all_dil = wb_dilution(d.get("dilution"))
        name = d.get("name") or ""
        host = d.get("host") or ""

        ws.cell(row=row, column=2).value = host or "未检索到"
        ws.cell(row=row, column=3).value = "Proteintech"
        ws.cell(row=row, column=4).value = d.get("catalog") or cat
        ws.cell(row=row, column=6).value = wb_dil or "未检索到"

        notes = []
        if old_host and host and str(old_host).strip().lower() != host.lower():
            notes.append(f"原表宿主记为 {old_host}，官网为 {host}")
        if old_dil and wb_dil:
            rng = parse_range(wb_dil)
            old_rng = parse_range(old_dil)
            if rng and old_rng:
                if not (rng[0] <= old_rng[0] and old_rng[1] <= rng[1]):
                    notes.append(f"原表稀释比 {old_dil} 不在官网 WB 区间 {wb_dil} 内")
            elif str(old_dil).strip() not in str(wb_dil):
                notes.append(f"原表稀释比 {old_dil}，官网 WB 推荐 {wb_dil}")

        if notes:
            from openpyxl.comments import Comment
            ws.cell(row=row, column=2).comment = Comment("；".join(notes), "检索工具")
            ws.cell(row=row, column=2).comment.width = 260
            ws.cell(row=row, column=2).comment.height = 70

        sources.append([row, target, "Proteintech", d.get("catalog") or cat,
                        "三鹰官网站内检索（按货号）", cat, d["_url"], now,
                        (name + ("；" + "；".join(notes) if notes else "")), "已检索"])

    # ---------- 二抗 ----------
    for i, (name, cat) in enumerate(SECONDARY):
        row = 12 + i
        ok, msg = probe_beyotime(cat)
        if not ok:
            from openpyxl.comments import Comment
            c = ws.cell(row=row, column=3)
            c.comment = Comment(f"碧云天官网站内检索“{cat}”无结果，此行沿用原表记录，请核对生产商与稀释比例。", "检索工具")
            c.comment.width = 260
            c.comment.height = 70
        sources.append([row, name, "未检索到（原表记 proteintech，待核对）", cat,
                        "碧云天官网站内检索（按货号）", cat, "",
                        now, msg if not ok else "命中", "未检索到" if not ok else "已检索"])

    # ---------- 来源工作表 ----------
    s2 = wb.create_sheet("检索来源")
    head = ["表内行号", "靶标 / 抗体", "生产商", "货号", "检索方式", "实际查询词",
            "产品页链接", "检索时间", "备注", "检索状态"]
    widths = [10, 28, 26, 16, 26, 14, 58, 17, 46, 10]
    s2.append(head)
    thin = Side(style="thin", color="BFBFBF")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    for c in range(1, len(head) + 1):
        cell = s2.cell(row=1, column=c)
        cell.font = Font(name="宋体", size=11, bold=True)
        cell.fill = PatternFill("solid", fgColor="E2EFD9")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = bd
    for rec in sources:
        s2.append(rec)
    for r in range(2, s2.max_row + 1):
        for c in range(1, len(head) + 1):
            cell = s2.cell(row=r, column=c)
            cell.font = Font(name="宋体", size=10)
            cell.alignment = Alignment(horizontal="center" if c in (1, 4, 6, 8, 10) else "left",
                                       vertical="center", wrap_text=True)
            cell.border = bd
        link = s2.cell(row=r, column=7)
        if link.value:
            link.hyperlink = link.value
            link.font = Font(name="宋体", size=10, color="0563C1", underline="single")
    for i, w in enumerate(widths, start=1):
        s2.column_dimensions[get_column_letter(i)].width = w
    s2.freeze_panes = "A2"

    wb.save(OUT)
    print("已生成：", OUT)
    for rec in sources:
        print(" ", rec[0], rec[1], "|", rec[3], "|", rec[9], "|", str(rec[8])[:60])


if __name__ == "__main__":
    try:
        main()
    finally:
        shutdown()
