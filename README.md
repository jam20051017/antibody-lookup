# 抗体信息快速检索工具

[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Playwright](https://img.shields.io/badge/Playwright-automation-2ead33.svg?logo=playwright&logoColor=white)](https://playwright.dev/)

> **EN:** Enter a target protein, and the tool searches 10 antibody vendors' official sites via Playwright, then exports a structured Excel sheet (catalog no., host, reactivity, applications, dilution) with source links for every row.

输入靶标名，自动到 10 家抗体厂商官网检索，把一抗 / 二抗参数汇总成一张结构清晰的 Excel —— 替代「逐个打开官网、抄下同一个靶标的抗体参数」这件事。

**核心原则：表里所有数据都来自目标网站的实际检索结果，逐条对应真实页面并附来源链接；检索不到的项标注「未检索到」，不推测、不补全。**

## 功能

- **10 家厂商一站检索**：Proteintech、Affinity、Bioss、CST、Invitrogen、abcam、Immunoway、Servicebio、Huilan、Abmart
- **条件筛选**：靶标 + 种属类别（Human / Mouse …）+ 应用（WB / IHC / IF / IP / FC / ELISA）
- **一抗 + 二抗**：二抗固定检索碧云天经典款（A0208 / A0216），读取 WB 推荐稀释范围
- **导出 Excel**：两张表 —— 「抗体信息」（与示例表同构，6 列 + 二抗区块）、「各厂商对照」（带产品页链接）
- **稀释比归一**：取官网 WB 区间中位数，归到最接近的 500 整数倍
- **证据快照**：`证据快照/` 保留每次检索的页面快照，结果可溯源
- **图形界面**：本地浏览器打开，实时出表，点一下导出

## 快速开始

```bash
cd antibody_lookup
pip install -r requirements.txt
python -m playwright install chromium
python run.py                 # http://127.0.0.1:8765
```

Windows 也可以直接双击 `antibody_lookup/启动工具.bat`（首次运行会自动装依赖与浏览器组件）。

用法：左侧输入靶标（一行一个）→ 勾选站点 → 开始检索 → 导出 Excel（落在 `输出/`）。

## 目录

```
antibody_lookup/
├─ run.py               Web 服务入口
├─ app/                 检索逻辑与站点适配
├─ web/                 前端页面
├─ 证据快照/            按靶标保存的检索证据
├─ 输出/                导出的 Excel
└─ 启动工具.bat
交付说明.md             交付与打包说明（轻量版 / 完整版 zip）
```

详细字段口径见 [`antibody_lookup/README.md`](./antibody_lookup/README.md)。

## 说明

- 官网排版会变，站点适配可能需要随页面改版维护；证据快照可用于复核。
- 打包版（PyInstaller，免装 Python）见 `交付说明.md`，未纳入版本管理。
- 检索结果仅供实验选型参考，请以厂商官网最新说明书为准。

## 贡献与反馈

欢迎提 Issue 反馈失效的站点适配或字段问题。如果这个工具帮你省下了翻官网的时间，欢迎点个 ⭐ **Star** 支持一下。
