#!/usr/bin/env python3
"""build_catalog.py —— 插件中心目录页（docs/index.html）生成器（GitHub Pages）。

深渊工具生态的「人类可读入口」：App 只读 plugins.json（签名索引），这个页面把它渲染成
可浏览的目录，供用户在浏览器里了解每个引擎级插件、权限、依赖与来源。纯静态、零后端
（生态没有服务器，全部跑在 GitHub 上：索引走 raw + 签名，包走 Releases，目录走 Pages）。

纪律：
  - 确定性生成：同一份 plugins.json 任何时候打出来的字节完全相同（CI 用 --check 钉死漂移）；
  - 只渲染 plugins.json 里有的字段，不猜、不补；
  - 页面自包含（CSS / JS 内联），不引用任何外部资源。

用法：
  python3 tools/build_catalog.py           # 生成 docs/index.html
  python3 tools/build_catalog.py --check   # 校验 docs/index.html 与生成结果一致（CI）
退出码：0 = 通过；1 = 漂移或输入非法。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "plugins.json"
OUT = ROOT / "docs" / "index.html"

CATEGORY_LABELS = {
    "dev": "开发与构建",
    "system": "系统",
    "tools": "工具",
    "network": "网络",
}

MODULES_CATALOG = "https://abyss-tool.github.io/Abyss-Modules/"
APP_REPO = "https://github.com/abyss-tool/Abyss-Tools"
HUB_REPO = "https://github.com/abyss-tool/Abyss-Plugins"

CSS = """
:root{color-scheme:light dark;--bg:#0b0d12;--card:#121620;--ink:#e7ebf3;--muted:#98a2b3;--line:#232a38;--acc:#7cc4ff;--ok:#3ddc97;--warn:#ffcf5c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Noto Sans CJK SC",sans-serif}
header{padding:40px 20px 12px;max-width:1040px;margin:0 auto}
h1{font-size:28px;margin:0 0 6px}
p.lead{color:var(--muted);margin:0 0 10px}
code{background:#1b2230;padding:2px 6px;border-radius:6px;font-size:13px}
nav{max-width:1040px;margin:0 auto;padding:0 20px 8px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.chip{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:6px 12px;cursor:pointer;font-size:13px}
.chip span{color:var(--muted);margin-left:4px}
.chip.active{border-color:var(--acc);color:var(--acc)}
input[type=search]{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:7px 14px;font-size:13px;min-width:220px;margin:0 0 12px 20px}
main{max-width:1040px;margin:0 auto;padding:0 20px 60px;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}
article{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:8px}
h2{font-size:17px;margin:0;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.icon{font-size:22px}
.badge{font-size:11px;border-radius:6px;padding:2px 7px;border:1px solid var(--line);color:var(--muted)}
.badge.ok{color:var(--ok);border-color:var(--ok)} .badge.warn{color:var(--warn);border-color:var(--warn)}
.mid{color:var(--muted);font-size:13px;word-break:break-word}
.caps{display:flex;flex-wrap:wrap;gap:4px}
.caps span{font-size:11px;background:#1b2230;border-radius:6px;padding:2px 6px;color:var(--muted)}
a{color:var(--acc);text-decoration:none} a:hover{text-decoration:underline}
footer{color:var(--muted);text-align:center;padding:24px;font-size:13px}
.empty{grid-column:1/-1;color:var(--muted);text-align:center;padding:40px}
@media (prefers-color-scheme:light){:root{--bg:#f6f7fb;--card:#fff;--ink:#111827;--muted:#5b6472;--line:#e3e6ec} code,.caps span,input[type=search]{background:#eef1f6}}
"""

JS = """
const PLUGINS=%s;
const grid=document.getElementById('grid');
const esc=s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));
const CATS=%s;
function matches(p,q){
  if(!q)return true;
  const hay=[p.name,p.id,p.summary,p.repo,p.category,(CATS[p.category]||p.category)].join(' ').toLowerCase();
  return q.toLowerCase().split(/\\s+/).filter(Boolean).every(w=>hay.includes(w));
}
function render(cat,q){
  const list=PLUGINS.filter(p=>(!cat||p.category===cat)&&matches(p,q));
  grid.innerHTML=list.length?list.map(p=>`<article>
    <h2><span class="icon">${esc(p.icon||'🧩')}</span>${esc(p.name)}<span class="badge">${esc(CATS[p.category]||p.category)}</span><span class="badge">v${esc(p.version)}</span></h2>
    <div class="mid">${esc(p.summary)}</div>
    <div class="mid"><code>${esc(p.id)}</code> · 需要 App ≥ ${esc(p.minApp)}</div>
    <div class="mid">Android 权限（${p.permissions.length}）：${p.permissions.length?p.permissions.map(x=>`<span class="caps"><span>${esc(x)}</span></span>`).join(''):'无'}</div>
    ${p.depends.length?`<div class="mid">依赖：${p.depends.map(d=>esc(d.pluginId)+(d.optional?'（可选）':'')).join('、')}</div>`:''}
    <div>${p.apk?'<span class="badge ok">APK 已发布</span>':'<span class="badge warn">APK 暂未发布</span>'}
      · <a href="https://github.com/${esc(p.repo)}" rel="noopener">源码仓库</a>
      · <a href="${esc(p.changelogUrl||'')}" rel="noopener">更新日志</a></div>
  </article>`).join(''):'<div class="empty">没有匹配的插件</div>';
}
document.getElementById('chips').addEventListener('click',e=>{
  const b=e.target.closest('.chip');if(!b)return;
  document.querySelectorAll('.chip').forEach(c=>c.classList.toggle('active',c===b));
  render(b.dataset.cat,document.getElementById('q').value);
});
document.getElementById('q').addEventListener('input',e=>{
  const active=document.querySelector('.chip.active');
  render(active?active.dataset.cat:'',e.target.value);
});
render('','');
"""


def esc_attr(text: str) -> str:
    return (
        str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category, category)


def load_plugins() -> list[dict]:
    data = json.loads(INDEX.read_text(encoding="utf-8"))
    plugins = data.get("plugins")
    if not isinstance(plugins, list):
        raise SystemExit("plugins.json 没有 plugins 数组")
    return plugins


def build() -> str:
    plugins = load_plugins()
    categories: list[str] = []
    for p in plugins:
        if p.get("category") not in categories:
            categories.append(p.get("category", ""))
    counts = {c: sum(1 for p in plugins if p.get("category") == c) for c in categories}
    chips = ['<button class="chip active" data-cat="">全部 <span>%d</span></button>' % len(plugins)]
    for c in categories:
        chips.append('<button class="chip" data-cat="%s">%s <span>%d</span></button>' % (esc_attr(c), esc_attr(category_label(c)), counts[c]))
    view = [
        {
            "id": p.get("id"),
            "name": p.get("name"),
            "icon": p.get("icon"),
            "category": p.get("category"),
            "version": p.get("version"),
            "minApp": p.get("minApp"),
            "summary": p.get("summary"),
            "repo": p.get("repo"),
            "permissions": p.get("permissions") or [],
            "depends": [{"pluginId": d.get("pluginId"), "optional": bool(d.get("optional"))} for d in (p.get("depends") or [])],
            "apk": bool(p.get("apk")),
            "changelogUrl": p.get("changelogUrl"),
        }
        for p in plugins
    ]
    return (
        "<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>深渊工具插件中心 · 引擎级插件目录</title>\n"
        "<meta name=\"description\" content=\"深渊工具（Abyss Tools）插件生态：引擎级插件目录，索引经 Ed25519 签名。\">\n"
        "<style>%s</style>\n</head>\n<body>\n<header>\n<h1>🧩 深渊工具插件中心</h1>\n"
        "<p class=\"lead\">深渊工具（Abyss Tools）引擎级插件的官方索引目录。App 从这里拉取 <code>plugins.json</code>"
        "（Ed25519 detached 签名，客户端先验签再解析）；每个插件是独立仓库，自带 CI 门禁与独立补丁通道。</p>\n"
        "<p class=\"lead\">在 App 里打开「插件」页即可安装。提交插件见 <a href=\"%s/blob/main/docs/ADDING_PLUGINS.md\">提交指南</a>；"
        "脚本模块（anurjs）生态见 <a href=\"%s\">模块仓库目录</a>。</p>\n</header>\n"
        "<nav id=\"chips\" aria-label=\"分类筛选\">%s</nav>\n"
        "<div style=\"max-width:1040px;margin:0 auto;padding:0 20px\"><input id=\"q\" type=\"search\" placeholder=\"搜索插件、ID 或仓库\" aria-label=\"搜索\"></div>\n"
        "<main id=\"grid\"></main>\n"
        "<footer>abyss-plugin-index-v1 · 共 %d 个插件 · <a href=\"%s\">GitHub</a> · <a href=\"%s/blob/main/plugins.json\">plugins.json</a> · "
        "<a href=\"%s\">主程序</a></footer>\n<script>%s</script>\n</body>\n</html>\n"
    ) % (
        CSS,
        HUB_REPO,
        MODULES_CATALOG,
        "".join(chips),
        len(plugins),
        HUB_REPO,
        HUB_REPO,
        APP_REPO,
        JS
        % (
            # 嵌进 <script> 的 JSON 把 < / > / & 转成 \u 转义：索引里任何文本都不可能提前闭合脚本块
            json.dumps(view, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
            json.dumps(CATEGORY_LABELS, ensure_ascii=False),
        ),
    )


def main() -> int:
    html = build()
    if "--check" in sys.argv:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != html:
            print("::error::docs/index.html 与 build_catalog.py 的生成结果不一致（运行 python3 tools/build_catalog.py 后提交）")
            return 1
        print("[catalog] ✓ docs/index.html 与生成结果一致（%d 字节）" % len(html.encode("utf-8")))
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print("[catalog] ✓ 已生成 docs/index.html（%d 字节）" % len(html.encode("utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
