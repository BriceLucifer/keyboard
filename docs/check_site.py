"""构建后检查 docs/public：中英文页面一一对应；站内链接、图片、模型、脚本都存在；英文页正文没有中文。
用法：hugo -s docs && .venv/bin/python docs/check_site.py"""
import re
from pathlib import Path
from urllib.parse import urlparse, unquote

PUB = Path(__file__).resolve().parent / "public"
CJK = re.compile(r"[⺀-鿿　-〿＀-￯]")
ok = True


def chk(c, msg):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + msg)


pages = sorted(p for p in PUB.rglob("index.html") if "/zh/" not in str(p.relative_to(PUB).as_posix() + "/")[:4])
en = {p.relative_to(PUB / "en").parent.as_posix() for p in PUB.glob("en/**/index.html")}
zh = {p.relative_to(PUB).parent.as_posix() for p in PUB.glob("**/index.html") if not p.relative_to(PUB).as_posix().startswith(("en/", "zh/"))}
chk(zh == en and len(zh) == 10, f"中英文页面一一对应：{len(zh)} / {len(en)} 页" + ("" if zh == en else f"，差异 {zh ^ en}"))
bad, n = [], 0
for f in PUB.rglob("*.html"):
    s = f.read_text()
    for url in re.findall(r'(?:href|src)="([^"]+)"', s):
        u = urlparse(url)
        if u.scheme or url.startswith(("#", "mailto:", "//")):
            continue
        n += 1
        t = (f.parent / unquote(u.path)).resolve()
        if t.is_dir():
            t = t / "index.html"
        if not t.exists():
            bad.append((str(f.relative_to(PUB)), url))
chk(not bad, f"站内链接和资源 {n} 个都存在" + (f"，缺 {bad[:5]}" if bad else ""))
leak = []
for f in PUB.glob("en/**/index.html"):
    body = re.search(r"<main.*?</main>", f.read_text(), re.S).group(0)
    text = re.sub(r"<[^>]+>", " ", body)
    hits = set(CJK.findall(text))
    if hits:
        leak.append((str(f.relative_to(PUB)), "".join(sorted(hits))[:20]))
chk(not leak, "英文页正文里没有中文" + (f"：{leak}" if leak else ""))
models = re.findall(r'src="([^"]+\.glb)"', "".join(p.read_text() for p in PUB.rglob("*.html")))
chk(len(set(models)) >= 4, f"页面引用了 {len(set(models))} 个 3D 模型")
print("\n全部通过" if ok else "\n有失败项")
raise SystemExit(0 if ok else 1)
