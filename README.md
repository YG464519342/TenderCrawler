# TenderCrawler

[![版本](https://img.shields.io/badge/version-1.0.0-blue)](version.py)

中国五矿集团供应链管理平台（`ec.minmetals.com.cn`）采购/招标信息抓取、对比与招标时间解析工具。支持 **Web 控制台**、**命令行** 与 **Windows 一键启动**（`start.bat`）。当前版本 **v1.0.0**（版本号见 `version.py`，命令行可用 `python crawler.py --version` 查看）。

当前只内置一个站点：**中国五矿集团供应链管理平台**（`minmetals`）。可按关键词或发布单位检索公告，在站内直接查看公告正文（无需登录五矿），导出 CSV/JSON，自动与上一次同站点结果对比，并解析招标公告的文件获取时间与投标截止时间。

## 仓库

- 源项目：https://github.com/ir-st/TenderCrawler （远程 `origin`，主分支 `main`）
- Fork：https://github.com/YG464519342/TenderCrawler （远程 `fork`，开发分支 `minmetals`）

## 支持站点

| 项目 | `minmetals` |
|------|-------------|
| 名称 | 中国五矿集团供应链管理平台 |
| 门户 | [采购信息](https://ec.minmetals.com.cn/open/home/purchase-info?tabIndex=0) |
| 数据方式 | JSON 接口（`cgxj/by-lx-page` 采购、`zbs/by-lx-page` 招标），SPA 页面 |
| 业务类型 | 采购公告、采购结果、成交公告、招标公告、中标候选人公示、中标结果公告、澄清公告、资格预审 |
| 默认间隔 | 6 秒（WAF 敏感，界面建议 ≥6 秒） |
| 人机验证 | 无登录要求，但请求需签名 + RSA 加密；WAF 对高频敏感，连续请求会返回「非法请求」 |
| 详情 | `cgs/<lx>`（采购）/ `zbs/<lx>`（招标），正文 + 结构化时间解析招标时间 |
| 招标时间解析 | 已支持（正文提取「投标截止时间/文件获取时间」） |

> **WAF 限制**：平台对连续请求较敏感，过快会返回「非法请求」（非 JSON）。请保持 **≥6 秒** 间隔，避免同 IP 高频；出现「非法请求」时增大间隔或稍后重试。

## 推荐关键词

默认关键词：**采购、招标**。

界面另提供安全类推荐词（勾选或命令行传入）：信息安全风险评估、商用密码评估、商用密码应用安全性评估、密码应用安全性评估、数据安全风险评估、网络安全等级保护测评、密评、渗透测试、代码审计、代码扫描、漏洞扫描。

**标题二次过滤默认关闭**（该过滤仅保留与上述安全/密评相关分类匹配的标题）。Web 端已不提供该选项；如需只关注安全/密评类公告，请在 CLI 加 `--strict-filter`。

## 环境

- Python 3.10+
- 依赖：`requests`、`flask`、`beautifulsoup4`、`cryptography`（见 `requirements.txt`）
- RSA 加密由 `cryptography` 完成，**无需系统 openssl**，`pip install -r requirements.txt` 即可部署。

```bash
pip install -r requirements.txt
```

## 启动方式

### Windows 一键启动（推荐）

双击项目根目录 `start.bat`（内部调用 `scripts/start.ps1`，已处理中文 Windows 控制台乱码）：

1. 检测 Python 3.10+
2. 安装 `requirements.txt` 依赖
3. 创建 `output/` 目录
4. 释放 5000 端口并启动 Web 服务
5. 自动打开浏览器 http://127.0.0.1:5000

关闭命令行窗口即停止服务。

### 手动启动

```bash
python -m pip install -r requirements.txt
python app.py
```

## Web 控制台

浏览器打开 http://127.0.0.1:5000 ，可：

- 选择关键词、业务类型（全选/取消全选）
- 设置日期范围、请求间隔、最多页数
- 查看实时进度与结果表格；标题跳转公告详情
- 下载 CSV / JSON

建议配置：关键词勾选 **采购/招标**（也可在「发布单位」按行填写单位名，如「中冶天工」），间隔 **6–8 秒**；标题二次过滤默认关闭。

结果区三个标签页：

| 标签 | 说明 |
|------|------|
| **全部结果** | 抓取列表，含公告发布时间 |
| **对比分析** | 与同站点上一次快照对比，展示新增/消失/未变 |
| **招标时间** | 自动解析招标类公告的**招标文件获取时间**、**投标/递交截止时间** |

抓取完成后会自动：保存快照 → 生成对比报告 → 后台解析招标时间（可「重新抓取招标时间」）。

## 命令行

```bash
# 默认站点 minmetals：关键词 采购/招标 × 全部业务类型，输出 CSV + JSON 并自动对比
python crawler.py

# 只抓采购公告，限制页数（标题过滤默认关闭）
python crawler.py --keywords 采购 --types 采购公告 --max-pages 1

# 抓招标公告
python crawler.py --keywords 招标 --types 招标公告 --delay 8

# 只按发布单位抓（不填关键词）
python crawler.py --buyer 中冶天工 --types 招标公告 --max-pages 1

# 关键词 + 单位组合过滤
python crawler.py --keywords 采购 --buyer 中冶天工 --types 采购公告

# 只看安全/密评类（开启标题二次过滤）
python crawler.py --strict-filter

# 仅输出 JSON
python crawler.py --format json
```

> `--delay` 省略（0）时使用站点默认间隔（五矿 6 秒）。

## 输出文件

结果保存在 `output/` 目录：

| 文件 | 来源 | 示例 |
|------|------|------|
| `web_{站点}_{时间}.json/.csv` | Web 控制台 | `web_minmetals_20261210_115135.json` |
| `tenders_{站点}_{时间}.json/.csv` | 命令行 | `tenders_minmetals_20261210_092015.json` |
| `compare_{站点}_{时间}.json` | 自动对比 | `compare_minmetals_20261210_115135.json` |
| `bulletin_{站点}_{时间}.json` | 招标时间解析 | `bulletin_minmetals_20261210_190041.json` |

## 结果对比

逻辑见 `compare.py`：

1. 在 `output/` 查找**同一站点**、时间戳**紧邻上一次**的 JSON 快照。
2. 以 `business_id + 业务类型` 匹配（无 ID 时回退 URL 或标题）。
3. 首次抓取某站点无历史快照，不生成有效 diff。

```python
from pathlib import Path
from compare import compare_with_previous, format_compare_report

result = compare_with_previous(
    Path("output"),
    site_id="minmetals",
    current_json_path=Path("output/web_minmetals_20261210_115135.json"),
)
print(format_compare_report(result))
```

## 招标时间解析

逻辑见 `bulletin_detail.py`，针对招标类公告：

| 数据来源 | 提取字段 |
|----------|----------|
| 详情接口 `zbs/<lx>`（招标）/ `cgs/<lx>`（采购） | 文件获取时间、投标/递交截止时间 |

正文格式因项目而异，部分公告可能显示「未识别」，可手动「重新抓取招标时间」。

## 抓取逻辑

**minmetals（中国五矿集团供应链管理平台）**

1. 列表接口 `POST /open/homepage/cgxj/by-lx-page`（采购）或 `zbs/by-lx-page`（招标），参数含 `lx`（类型代码）与 `pageIndex`。
2. 每个请求需：`POST /open/homepage/public` 取 RSA 公钥 → `sign = md5(JSON.stringify(param))` → `{...param, sign, timeStamp}` 经 RSA PKCS#1 v1.5 分段加密 → POST `{"param": <密文>}`。
3. 分页 `numPerPage=50`、`pageNum` 恒为 0，以「返回空列表或不足一页」终止翻页。
4. WAF 敏感：异常时退避重试；建议间隔 ≥6 秒。
5. 字段映射：`mc`→标题、`bm`→编号、`rq`→发布时间、`dwmc`→单位、`businessclassification`→行业。

## 项目结构

```
TenderCrawler/
├── app.py              # Flask Web 服务
├── crawler.py          # 爬虫入口与 CLI（含 cebpub 兼容代码，未注册）
├── compare.py          # 快照对比
├── bulletin_detail.py  # 招标时间解析
├── records.py          # 记录结构与标题分类
├── detail.py           # cebpub 详情页参数（历史保留）
├── http_utils.py       # JSON 响应解析
├── start.bat           # Windows 一键启动 Web
├── scheduled_crawl.py  # 定时抓取入口
├── sites/
│   ├── registry.py          # 站点注册（当前仅 minmetals）
│   ├── minmetals_crawler.py # 五矿抓取
│   ├── minmetals_crypto.py  # 五矿签名 / RSA 分段加密
│   └── ccgp_crawler.py      # 历史保留（未注册）
├── templates/          # Web 页面
└── output/             # 抓取结果（git 忽略）
```

## 说明

- 请合理设置请求间隔（**≥6 秒**），避免限流或超时。
- 导出含 `business_id`、`tender_project_code`、`portal_url`、`publish_time` 等字段。
- 仅供个人学习与信息汇总，请遵守各平台使用条款与相关法律法规。

## OpenClaw 技能包（每日 12:00 定时抓取）

技能目录：`openclaw/tender-crawler/`

```bash
# 安装技能（推荐全局，便于 isolated cron 加载）
openclaw skills install ./openclaw/tender-crawler --global

# Windows 一键安装引导
openclaw\install-skill.bat
```

在 `~/.openclaw/openclaw.json` 合并 `openclaw/tender-crawler/openclaw.config.example.json5`，设置 `TENDER_CRAWLER_HOME` 为本项目路径。

**注册每天北京时间 12:00 定时任务**：让 OpenClaw Agent 执行 `cron.add`，配置见 `openclaw/tender-crawler/cron-job.example.json`（`0 12 * * *`，`tz: Asia/Shanghai`）。

**手动测试定时抓取：**

```bash
python scheduled_crawl.py --max-pages 3 --json-summary
# 或
python openclaw/tender-crawler/scripts/run_daily_crawl.py
```

定时任务默认抓取 **minmetals**，输出 `cron_{站点}_{时间}.csv/json` 及对比报告。详见技能内 `SKILL.md`。

## 版本记录

版本号定义见 `version.py`（语义化版本），命令行 `python crawler.py --version` 查看当前版本。

### v1.0.0（2026-11-02）

- 首个声明版本。
