"""界面中英切换（ui/static/i18n.js）：每条界面中文文案都有英文；翻译逻辑用 macOS 自带的 JXA 跑（没有就跳过）。"""
import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "src/accuratejob/ui/static"
HAN = re.compile(r"[\u4e00-\u9fff]")
# 只在代码里拼接、不会单独显示的片段（拼好后的整句在对照表里）
FRAGMENTS = {"移除抬头", "行、引语", "段、引文", "处", "（演示）", "中文 / English"}
NESTED = ("数据不足：",)   # 模板里套模板，整句按 “数据不足：{}” + “{} 还差 {}” 翻译


def _keys() -> set[str]:
    src = (STATIC / "i18n.js").read_text(encoding="utf-8")
    return {json.loads(f'"{k}"') for k in re.findall(r'^\s+"((?:[^"\\]|\\.)*)":', src, re.M)}


def _ui_strings() -> set[str]:
    src = (STATIC / "app.js").read_text(encoding="utf-8") + (STATIC / "index.html").read_text(encoding="utf-8")
    src = re.sub(r"^\s*//.*$", "", src, flags=re.M)
    found = set()
    for a, b, c in re.findall(r'"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`|>([^<>{}\n]*[\u4e00-\u9fff][^<>{}\n]*)<', src):
        x = (a or b or c).strip()
        if not HAN.search(x) or "${" in x and "`" in x:
            continue
        x = re.sub(r"\$\{(?:[^{}]|\{[^{}]*\})*\}", "{}", x).replace("\\n", "\n")
        found.add(x.strip())
    # 不带引号的对象键也会显示出来：kv({ 分档原因: … })
    found |= set(re.findall(r"[{,]\s*([\u4e00-\u9fff][\w\u4e00-\u9fff]*)\s*:", src))
    return found


# 后端文案：只在命令行、模型提示词或解析规则里出现，界面看不到的文件 / 片段
NOT_IN_UI = {"cli.py", "voice_experiment.py", "evaluation.py", "queue_prune.py", "catalog.py"}
NOT_SHOWN = (
    "education|", "(?:work |", "(?:selected |", "(?:technical )", "(?P<", "universit|", "至今", "\\b(?:present", "^## Q: ",   # 解析用的正则
    "<!-- 直接修改",                                                    # 整行注释，渲染时去掉
    "界面：", "端口 ", "独立窗口需要", "AccurateJob 界面", "AccurateJob 界面", "有任务正在运行", "“{}”还没结束",   # 终端 / 双语的系统对话框
    "这家公司已经有", "(预回答库", "快投：核实简历版本", "和短求职信", "，无需准备求职信", "，确认无误后由你提交",   # 拼接片段，整句在表里
    "（可以从资料里", "（是差距", "JD 提到", "；加分项满足", " · 已上传", " · 缺通用求职信", "，缺 ", " ⚠️需人工",
    "  （顺序已调整）", "  <!-- JD 命中", "（访问申请链接后确认）", " 个人资料使用 example",
    "# 待投递队列", "抓取 {} → ", "模型调用：", "去重：合并", "⚠️ 本次采集", "精投（", "快投（", "待分档或历史", "| 分数 | id", "| {} | `{}` |",  # 队列 README，只在磁盘上看
    "尚未生成材料", " · 旧版", "## 疑似重复", "规则无法确定", "| 新职位", "## 已处理过", "- {} · {}（{}）→", "## 同质化", "数值越接近 1",
    "## ⚠️ 需要更新", "⚠️ 求职信相似度", "投递方式 · ",
    "打开投递链接 → ", "(无 LLM：未生成风格描述",     # 含反引号但不经 Markdown 渲染，整句在表里
)


def _backend_strings() -> set[str]:
    """src/accuratejob 里所有含中文的字符串模板，按 Markdown 渲染后的文字段切开。"""
    out = set()
    for path in STATIC.parents[1].rglob("*.py"):
        if path.name in NOT_IN_UI:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        skip = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
        skip |= {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        for n in ast.walk(tree):
            if id(n) in skip:
                continue
            if isinstance(n, ast.JoinedStr):
                text = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                text = re.sub(r"%[-.\d]*[sdf]", "{}", n.value)
            else:
                continue
            if not HAN.search(text) or text.startswith(NOT_SHOWN) or len(text) > 600:     # 很长的是模型提示词
                continue
            text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"</?(?:details|summary)>", "", text))
            for part in re.split(r"\n|\*\*|`|\|", text):
                part = re.sub(r"^\s*(?:#+ |> |- |· )", "", part).strip()
                if HAN.search(part):
                    out.add(part)
    return out


def test_every_ui_string_has_an_english_entry():
    keys = _keys()
    missing = sorted(x for x in _ui_strings() if x not in keys and x not in FRAGMENTS and not x.startswith(NESTED))
    assert not missing, "i18n.js 缺少英文：\n" + "\n".join(missing)


def _run_tr(tmp_path, texts: list[str]) -> list[str]:
    script = tmp_path / "t.js"
    script.write_text("""
ObjC.import('Foundation');
const src = $.NSString.stringWithContentsOfFileEncodingError('%s', $.NSUTF8StringEncoding, null).js;
var window = {}; var localStorage = { getItem: () => "en", setItem: () => {} };
var document = { documentElement: {}, getElementById: () => null, body: null, title: "", addEventListener: () => {} };
var NodeFilter = {}; function MutationObserver() { this.observe = () => {}; this.disconnect = () => {}; }
window.confirm = () => true; window.alert = () => {}; window.prompt = () => "";
eval(src);
JSON.stringify(%s.map(window.tr));
""" % (STATIC / "i18n.js", json.dumps(texts, ensure_ascii=False)), encoding="utf-8")
    out = subprocess.run(["osascript", "-l", "JavaScript", str(script)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


needs_jxa = pytest.mark.skipif(not shutil.which("osascript"), reason="需要 macOS 的 JXA 来运行 JS")


@needs_jxa
def test_every_backend_message_translates(tmp_path):
    texts = sorted(_backend_strings())
    assert len(texts) > 300
    got = _run_tr(tmp_path, [t.replace("{}", "X1") for t in texts])
    missing = [t for t, g in zip(texts, got) if HAN.search(g)]
    assert not missing, "界面切到英文后仍是中文：\n" + "\n".join(missing)


@needs_jxa
def test_joined_and_markdown_text(tmp_path):
    cases = {
        "扩写结果改动了你的原句，已保留原文；目标 120–220 词，当前 96 词":
            "The expansion changed your sentences; kept the original; Target 120–220 words; now 96",
        "：sql, python": ": sql, python",
        "[ ] 没确认投递页有没有求职信栏：有就附上，没有就不用":
            "[ ] Not sure the page has a cover letter field: attach one if it does",
        "⚠️ 需人工 · 保留率 94% · 风格相似度 0.89 · 106 词 · 模型 none · 尝试 2 次":
            "⚠️ Needs review · Retention 94% · Style similarity 0.89 · 106 words · Model none · Attempts 2",
        "调整：Acme（第 2, 1 条）; Beta（第 3 条）": "Reordered: Acme (bullets 2, 1); Beta (bullets 3)",
        "Built A; shipped B  <!-- 原第 5 条 · 0.75 · sim 0.03 -->": "Built A; shipped B  <!-- originally #5 · 0.75 · sim 0.03 -->",
        "04:26:01 INFO    accuratejob.pipeline · 抓取 4 条，新职位 3 条，待处理 2 条":
            "04:26:01 INFO    accuratejob.pipeline · Fetched 4, new 3, to process 2",
    }
    assert dict(zip(cases, _run_tr(tmp_path, list(cases)))) == cases


@needs_jxa
def test_translation_rules(tmp_path):
    got = _run_tr(tmp_path, [
        "3 分钟前", "✓ 为什么想做这个岗位 1", "已过滤: 4", "标题含排除词：senior；要求 7+ 年经验（上限 3）",
        "20261218T0426-ab · 同一条记录再次出现", "已删除空话：I am excited.", "Alex Demo 写的原话", "  停止  ", "x" * 500 + "中",
    ])
    assert got[:6] == ["3 min ago", "✓ Why this role 1", "Filtered: 4",
                       "Title has an excluded word: senior; Requires 7+ years (limit 3)",
                       "20261218T0426-ab · Same record seen again", "Removed filler: I am excited."]
    assert got[6] == "Alex Demo 写的原话"          # 不在表里的内容（你的资料、原文）保持原样
    assert got[7] == "  Stop  "                    # 保留前后空白
    assert got[8] == "x" * 500 + "中"              # 长文本不做模式匹配
