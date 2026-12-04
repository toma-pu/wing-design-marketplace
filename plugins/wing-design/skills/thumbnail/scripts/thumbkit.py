#!/usr/bin/env python3
"""WING DESIGN サムネ作成キット。Claude の作業環境（クラウド）で動く。外部APIキー不要。

使い方（すべて python3 thumbkit.py <コマンド> ...）
  setup                         必要な部品とフォントを用意する（毎セッション最初に1回）
  sheet  VIDEO OUT.jpg [--every 15] [--start S --dur D]   動画のコマ一覧（時刻入り）
  grab   VIDEO T OUT.jpg        T秒のコマを原寸で書き出す
  cutout IMAGE OUT.png [--crop x,y,w,h]   人物を切り抜く（フチなし・穴埋め済み）
  bg     IMAGE OUT.jpg [--crop x,y,w,h] [--blur 12] [--size 1280x720]  背景用にぼかす
  yt     OUT.jpg URL [URL ...]  YouTube動画URLのサムネを集めて一覧にする（各画像も保存）
  channel OUT.jpg CHANNEL_URL [--top 8]   チャンネルの最近の動画から再生数上位のサムネ一覧
  gallery OUT_PREFIX [--genre business-education] [--taste ...] [--n 20]  ギャラリー最新サムネ一覧
  build  SPEC.json OUTDIR       設計図から 確認用PNG・キャンバス用ファイル・Canva用パワポ を同時に書き出す
  canvas-fill OUTDIR ASSETS.json   キャンバス用ファイルの画像の場所をアップロード先に置き換える
"""
import json, os, re, subprocess, sys, io, math, pathlib, html as H

HERE = pathlib.Path(__file__).resolve().parent
CACHE = pathlib.Path(os.environ.get("WD_CACHE", pathlib.Path.home() / ".cache" / "wing-design"))
FONT_DIR = CACHE / "fonts"
FONTS = {k: v for k, v in json.load(open(HERE / "fonts.json")).items() if not k.startswith("_")}
GH = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
CHROME_CANDIDATES = ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def chrome():
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    return None


# ---------------------------------------------------------------- setup
def cmd_setup(a):
    need = []
    for mod, pkg in [("rembg", "rembg[cpu]"), ("cv2", "opencv-python-headless"), ("pptx", "python-pptx"),
                     ("playwright", "playwright"), ("PIL", "pillow"), ("fontTools", "fonttools")]:
        try:
            __import__(mod)
        except ImportError:
            need.append(pkg)
    if need:
        print("部品を入れています:", " ".join(need), flush=True)
        sh([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", *need])
    if not chrome():
        print("ブラウザを入れています", flush=True)
        sh([sys.executable, "-m", "playwright", "install", "chromium"])
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    for k, f in FONTS.items():
        dst = FONT_DIR / pathlib.Path(f["gh"]).name
        if not dst.exists():
            sh(["curl", "-sfL", "-g", "-o", str(dst), GH + f["gh"]])
    # 切り抜きモデルを先に読み込んでおく
    from rembg import new_session
    new_session("u2net_human_seg")
    print(json.dumps({"ok": True, "fonts": len(FONTS), "cache": str(CACHE)}, ensure_ascii=False))


def font_file(key):
    return FONT_DIR / pathlib.Path(FONTS[key]["gh"]).name


# ---------------------------------------------------------------- 素材
def cmd_sheet(a):
    every, start, dur = a.get("--every", "15"), a.get("--start"), a.get("--dur")
    pre = ["-ss", start] if start else []
    post = ["-t", dur] if dur else []
    font = next((str(p) for p in [font_file("noto-black"), pathlib.Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc")] if p.exists()), "")
    base = float(start or 0)
    vf = (f"fps=1/{every},scale=320:-2,"
          f"drawtext=fontfile='{font}':text='%{{pts\\:hms\\:{base}}}':x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black,"
          f"tile=6x6")
    out = a["_"][1]
    stem, ext = os.path.splitext(out)
    sh(["ffmpeg", "-v", "error", "-y", *pre, "-skip_frame", "nokey", "-i", a["_"][0], *post, "-vf", vf, "-vsync", "0", f"{stem}_%02d{ext}"])
    print("\n".join(sorted(str(p) for p in pathlib.Path(out).parent.glob(pathlib.Path(stem).name + "_*" + ext))))


def cmd_grab(a):
    v, t, out = a["_"]
    sh(["ffmpeg", "-v", "error", "-y", "-ss", t, "-i", v, "-frames:v", "1", "-q:v", "2", out])
    print(out)


def parse_crop(s):
    return tuple(int(v) for v in s.split(",")) if s else None


def cmd_cutout(a):
    import numpy as np, cv2
    from PIL import Image, ImageFilter
    from rembg import remove, new_session
    src, out = a["_"]
    im = Image.open(src).convert("RGB")
    c = parse_crop(a.get("--crop"))
    if c:
        im = im.crop((c[0], c[1], c[0] + c[2], c[1] + c[3]))
    scale = min(1.0, 1100 / max(im.size))
    small = im.resize((int(im.width * scale), int(im.height * scale)))
    m = remove(small, session=new_session("u2net_human_seg"), post_process_mask=True).split()[3]
    alpha = m.resize(im.size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.2))
    al = np.array(alpha).astype(np.float32)
    al = np.clip((al - 50) * 255 / 130, 0, 255).astype(np.uint8)  # 半透明のムラをなくす
    hole = (al <= 128).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(hole, connectivity=4)
    for i in range(1, n):  # 人物の内側の小さな穴だけ埋める
        x, y, w, h, area = st[i]
        if area < 0.002 * al.size and x > 0 and y > 0 and x + w < al.shape[1] and y + h < al.shape[0]:
            al[lab == i] = 255
    im.putalpha(Image.fromarray(al))
    im = im.crop(im.getbbox())
    if max(im.size) > 1600:
        im.thumbnail((1600, 1600))
    im.save(out)
    print(json.dumps({"out": out, "size": im.size}))


def cmd_bg(a):
    from PIL import Image, ImageFilter, ImageEnhance
    src, out = a["_"]
    W, Hh = (int(v) for v in a.get("--size", "1280x720").split("x"))
    im = Image.open(src).convert("RGB")
    c = parse_crop(a.get("--crop"))
    if c:
        im = im.crop((c[0], c[1], c[0] + c[2], c[1] + c[3]))
    r = max(W / im.width, Hh / im.height)
    im = im.resize((math.ceil(im.width * r), math.ceil(im.height * r)))
    l, t = (im.width - W) // 2, (im.height - Hh) // 2
    im = im.crop((l, t, l + W, t + Hh)).filter(ImageFilter.GaussianBlur(float(a.get("--blur", "12"))))
    ImageEnhance.Brightness(im).enhance(float(a.get("--bright", "1.05"))).save(out, quality=92)
    print(out)


# ---------------------------------------------------------------- 参考集め
def fetch(url, binary=False):
    r = subprocess.run(["curl", "-sfL", "-A", "Mozilla/5.0", url], capture_output=True)
    if r.returncode:
        return None
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def yt_id(u):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([\w-]{11})", u)
    return m.group(1) if m else (u if re.fullmatch(r"[\w-]{11}", u) else None)


def yt_thumb(vid):
    from PIL import Image
    for q in ("maxresdefault", "hqdefault"):
        b = fetch(f"https://i.ytimg.com/vi/{vid}/{q}.jpg", binary=True)
        if b:
            im = Image.open(io.BytesIO(b)).convert("RGB")
            if im.width >= 400:
                return im
    return None


def contact(images, labels, out, cols=2, w=640):
    from PIL import Image, ImageDraw, ImageFont
    h = w * 9 // 16
    rows = math.ceil(len(images) / cols) or 1
    sheet = Image.new("RGB", (cols * w, rows * (h + 30)), "white")
    try:
        f = ImageFont.truetype(str(font_file("noto-black")), 18)
    except Exception:
        f = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for i, (im, lab) in enumerate(zip(images, labels)):
        x, y = (i % cols) * w, (i // cols) * (h + 30)
        sheet.paste(im.resize((w, h)), (x, y))
        d.text((x + 6, y + h + 4), lab[:40], fill="black", font=f)
    sheet.save(out, quality=88)


def cmd_yt(a):
    out, urls = a["_"][0], a["_"][1:]
    ims, labs, saved = [], [], []
    d = pathlib.Path(out).parent
    for u in urls:
        vid = yt_id(u)
        im = vid and yt_thumb(vid)
        if im:
            p = d / f"ref_{vid}.jpg"
            im.save(p, quality=92)
            meta = fetch(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json")
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {}
            ims.append(im); labs.append(meta.get("title", vid))
            saved.append({"file": str(p), "title": meta.get("title"), "channel": meta.get("author_name"), "channel_url": meta.get("author_url")})
    contact(ims, labs, out)
    print(json.dumps({"sheet": out, "images": saved}, ensure_ascii=False))


def cmd_channel(a):
    out, url = a["_"]
    top = int(a.get("--top", "8"))
    m = re.search(r"(UC[\w-]{22})", url)
    if not m:
        page = fetch(url) or ""
        m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', page)
    if not m:
        sys.exit("NO_CHANNEL_ID: チャンネルIDが分かりませんでした。WebFetchでチャンネルページから UC で始まるIDを調べて渡すか、人気動画のURLを yt コマンドで渡してください")
    feed = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}") or ""
    if "<entry>" not in feed:
        sys.exit("NO_FEED: 動画一覧が取れませんでした。人気動画のURLを yt コマンドで渡してください")
    vids = []
    for e in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
        vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", e).group(1)
        title = H.unescape(re.search(r"<title>(.*?)</title>", e).group(1))
        views = int((re.search(r'views="(\d+)"', e) or [0, 0])[1])
        vids.append((views, vid, title))
    vids.sort(reverse=True)
    ims, labs, info = [], [], []
    for views, vid, title in vids[:top]:
        im = yt_thumb(vid)
        if im:
            ims.append(im); labs.append(f"{views:,}回 {title}"); info.append({"id": vid, "views": views, "title": title})
    contact(ims, labs, out)
    print(json.dumps({"sheet": out, "videos": info}, ensure_ascii=False))


def cmd_gallery(a):
    from PIL import Image
    pre = a["_"][0]
    n = int(a.get("--n", "20"))
    url = "https://thumbnail-gallery.net/"
    if a.get("--genre"):
        url += "category/genre/" + a["--genre"]
    elif a.get("--taste"):
        url += "category/taste/" + a["--taste"]
    page = fetch(url) or ""
    srcs = list(dict.fromkeys(re.findall(r'src="(https://thumbnail-gallery\.net/wp-content/uploads/[^"]+?-1\.jpg)"', page)))[:n]
    ims = []
    for s in srcs:
        b = fetch(s.replace("-1.jpg", "-1-768x432.jpg"), binary=True) or fetch(s, binary=True)
        if b:
            ims.append(Image.open(io.BytesIO(b)).convert("RGB"))
    outs = []
    for k in range(0, len(ims), 10):
        o = f"{pre}_{k // 10 + 1}.jpg"
        contact(ims[k:k + 10], [""] * 10, o, w=384)
        outs.append(o)
    print(json.dumps({"from": url, "count": len(ims), "sheets": outs}, ensure_ascii=False))


# ---------------------------------------------------------------- 設計図 → 3形式
def load_spec(p):
    spec = json.load(open(p))
    spec.setdefault("size", [1280, 720])
    base = pathlib.Path(p).resolve().parent
    def fix(path):
        q = pathlib.Path(path)
        return str(q if q.is_absolute() else (base / q).resolve())
    if spec.get("background", {}).get("src"):
        spec["background"]["src"] = fix(spec["background"]["src"])
    for L in spec["layers"]:
        if L.get("src"):
            L["src"] = fix(L["src"])
    return spec


def prepare_assets(spec, outdir):
    """背景（影の焼き込み）・人物の後ろの形・矢印など、3形式で共通に使う画像を作る"""
    import numpy as np, cv2
    from PIL import Image, ImageDraw
    W, Hh = spec["size"]
    A = outdir / "assets"
    A.mkdir(parents=True, exist_ok=True)
    assets = {}
    bgc = spec.get("background", {})
    bg = Image.open(bgc["src"]).convert("RGBA").resize((W, Hh)) if bgc.get("src") else Image.new("RGBA", (W, Hh), bgc.get("color", "#222222"))
    shade = float(bgc.get("shade_bottom", 0))
    if shade:
        sh_h = int(bgc.get("shade_height", 160))
        g = Image.new("RGBA", (W, sh_h))
        dr = ImageDraw.Draw(g)
        for y in range(sh_h):
            dr.line([(0, y), (W, y)], fill=(0, 0, 0, int(255 * shade * min(1, y / (sh_h * 0.35)))))
        bg.alpha_composite(g, (0, Hh - sh_h))
    bg.convert("RGB").save(A / "background.jpg", quality=92)
    assets["background"] = A / "background.jpg"
    for i, L in enumerate(spec["layers"]):
        L["_id"] = f"L{i}"
        if L["type"] in ("image", "person"):
            im = Image.open(L["src"])
            if "w" not in L and "h" in L:
                L["w"] = round(L["h"] * im.width / im.height)
            if "h" not in L and "w" in L:
                L["h"] = round(L["w"] * im.height / im.width)
            ext = ".png" if im.mode in ("RGBA", "LA", "P") else ".jpg"
            dst = A / f"{L['_id']}{ext}"
            lim = (round(L["w"] * 1.5), round(L["h"] * 1.5))  # 表示サイズの1.5倍まで（重くしない）
            if im.width > lim[0] or im.height > lim[1]:
                im = im.copy(); im.thumbnail(lim, Image.LANCZOS)
            (im.save(dst) if ext == ".png" else im.convert("RGB").save(dst, quality=92))
            assets[L["_id"]] = dst
        if L["type"] == "person" and L.get("silhouette", {"grow": 8}) is not None:
            s = L.setdefault("silhouette", {})
            s.setdefault("grow", 8); s.setdefault("color", "#ffffff")
            im = Image.open(L["src"])
            sc = L["h"] / im.height
            g = max(1, int(round(s["grow"] / sc)))
            m = (np.array(im.split()[3]) > 128).astype(np.uint8) * 255
            m = cv2.copyMakeBorder(m, g, g, g, g, cv2.BORDER_CONSTANT, value=0)
            m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * g + 1, 2 * g + 1)))
            mk = Image.new("RGBA", (m.shape[1], m.shape[0]), (255, 255, 255, 0))
            mk.putalpha(Image.fromarray(m))
            mk.save(A / f"{L['_id']}_sil.png")
            assets[L["_id"] + "_sil"] = A / f"{L['_id']}_sil.png"
            cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            c = cv2.approxPolyDP(max(cs, key=cv2.contourArea), 1.2 / sc, True)[:, 0, :]
            s["_poly"] = [(L["x"] + (x - g) * sc, L["y"] + (y - g) * sc) for x, y in c]
            s["_box"] = (L["x"] - g * sc, L["y"] - g * sc, m.shape[1] * sc, m.shape[0] * sc)
    return assets


def font_css(spec, local):
    keys = {spec.get("font", "noto-black")} | {L.get("font", spec.get("font", "noto-black")) for L in spec["layers"] if L["type"] == "text"}
    if local:
        return "".join(f"@font-face{{font-family:'{FONTS[k]['family']}';src:url('{font_file(k).as_uri()}');font-weight:100 900}}" for k in keys)
    fam = "&amp;".join("family=" + FONTS[k]["family"].replace(" ", "+") + f":wght@{FONTS[k]['weight']}" for k in sorted(keys))
    return fam


def run_css(r, ff):
    css = [f"font-size: {r['size']}px", f"color: {r.get('color', '#ffffff')}"]
    if r.get("stroke"):
        css += [f"-webkit-text-stroke: {2 * r.get('stroke_w', 8)}px {r['stroke']}", "paint-order: stroke fill"]
    if r.get("shadow"):
        css.append(f"text-shadow: 0 {r.get('shadow_y', 6)}px 0 {r['shadow']}")
    if r.get("margin_left"):
        css.append(f"margin-left: {r['margin_left']}px")
    return "; ".join(css)


def body_html(spec, url):
    """キャンバスと確認用PNGで共通の中身。url(key) が画像の場所を返す"""
    W, Hh = spec["size"]
    ff = FONTS[spec.get("font", "noto-black")]["family"]
    out = [f'<div style="position: relative; width: {W}px; height: {Hh}px; overflow: hidden; font-family: \'{ff}\', sans-serif; font-weight: 900; background: #333333">',
           f'<img src="{url("background")}" alt="背景" style="position: absolute; left: 0px; top: 0px; width: {W}px; height: {Hh}px; object-fit: cover">']
    for L in spec["layers"]:
        t, n = L["type"], H.escape(L.get("name", L["type"]))
        if t in ("ellipse", "rect"):
            rad = "50%" if t == "ellipse" else f"{L.get('radius', 0)}px"
            bd = f"border: {L.get('stroke_w', 6)}px solid {L['stroke']}; " if L.get("stroke") else ""
            out.append(f'<div aria-hidden="true" title="{n}" style="position: absolute; left: {L["x"]}px; top: {L["y"]}px; width: {L["w"]}px; height: {L["h"]}px; border-radius: {rad}; background: {L.get("fill", "#ffffff")}; {bd}box-sizing: border-box"></div>')
        elif t == "image":
            out.append(f'<img src="{url(L["_id"])}" alt="{n}" style="position: absolute; left: {L["x"]}px; top: {L["y"]}px; width: {L["w"]}px; height: {L["h"]}px; object-fit: contain">')
        elif t == "person":
            s = L.get("silhouette")
            if s is not None:
                bx, by, bw, bh = s["_box"]
                shadow = "; filter: drop-shadow(0 10px 24px rgba(0,0,0,0.35))" if s.get("shadow", True) else ""
                out.append(f'<div class="sil-{L["_id"]}" aria-hidden="true" title="人物の後ろの形" style="position: absolute; left: {bx:.0f}px; top: {by:.0f}px; width: {bw:.0f}px; height: {bh:.0f}px; background: {s["color"]}{shadow}"></div>')
            out.append(f'<img src="{url(L["_id"])}" alt="{n}" style="position: absolute; left: {L["x"]}px; top: {L["y"]}px; height: {L["h"]}px">')
        elif t == "arrow":
            out.append(arrow_svg(L, inline=True))
        elif t == "text":
            lfam = FONTS[L.get("font", spec.get("font", "noto-black"))]["family"]
            just = {"left": "flex-start", "center": "center", "right": "flex-end"}[L.get("align", "left")]
            rot = f"; transform: rotate({L['rotate']}deg)" if L.get("rotate") else ""
            lines = L.get("lines") or [L["runs"]]
            y = L["y"]
            for li, runs in enumerate(lines):
                spans = "".join(f'<span style="{run_css(r, lfam)}">{H.escape(r["t"])}</span>' for r in runs)
                out.append(f'<div title="{n}" style="position: absolute; left: {L["x"]}px; top: {y}px; width: {L["w"]}px; display: flex; justify-content: {just}; align-items: baseline; line-height: 1; letter-spacing: {L.get("tracking", -0.02)}em; white-space: nowrap; font-family: \'{lfam}\', sans-serif{rot}">{spans}</div>')
                y += round(max(r["size"] for r in runs) * L.get("line_gap", 1.08))
    out.append("</div>")
    return "\n".join(out)


def arrow_svg(L, inline):
    w, h = L["w"], L["h"]
    d = L.get("d") or f"M{w - 10} 15 Q{w * 0.72:.0f} {h - 6} 24 {h * 0.68:.0f}"
    col, oc, sw = L.get("color", "#e60023"), L.get("outline", "#ffffff"), L.get("width", 9)
    # 矢じり：線の終わりの向きに合わせて自動で作る
    pts = [float(v) for v in re.findall(r"-?\d+\.?\d*", d)]
    ex, ey, px_, py_ = pts[-2], pts[-1], pts[-4], pts[-3]
    ang = math.atan2(ey - py_, ex - px_)
    hl = sw * 2.8
    p1 = (ex - hl * math.cos(ang - 0.6), ey - hl * math.sin(ang - 0.6))
    p2 = (ex - hl * math.cos(ang + 0.6), ey - hl * math.sin(ang + 0.6))
    head = f"M{p1[0]:.1f} {p1[1]:.1f} L{ex:.1f} {ey:.1f} L{p2[0]:.1f} {p2[1]:.1f}"
    paths = ""
    for c_, wdt in ((oc, sw * 2), (col, sw)):
        if not c_:
            continue
        for dd in (d, head):
            paths += f'<path d="{dd}" fill="none" stroke="{c_}" stroke-width="{wdt}" stroke-linecap="round" stroke-linejoin="round"></path>'
    pos = f' style="position: absolute; left: {L["x"]}px; top: {L["y"]}px; overflow: visible"' if inline else ""
    return f'<svg aria-hidden="true" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{pos}>{paths}</svg>'


def sil_css(spec, url):
    return "".join(
        f".sil-{L['_id']}{{-webkit-mask-image:url({url(L['_id'] + '_sil')});mask-image:url({url(L['_id'] + '_sil')});-webkit-mask-size:100% 100%;mask-size:100% 100%}}"
        for L in spec["layers"] if L["type"] == "person" and L.get("silhouette") is not None)


def render_png(html_path, out, w, h, transparent=False, scale=1):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        kw = {"executable_path": chrome()} if chrome() else {}
        b = p.chromium.launch(args=["--allow-file-access-from-files"], **kw)
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
        pg.goto(pathlib.Path(html_path).resolve().as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(out), omit_background=transparent)
        b.close()


def build_preview(spec, assets, outdir):
    from PIL import Image
    W, Hh = spec["size"]
    url = lambda k: pathlib.Path(assets[k]).resolve().as_uri()
    page = (f"<!doctype html><html lang='ja'><head><meta charset='utf-8'><style>{font_css(spec, True)}"
            f"body{{margin:0}}{sil_css(spec, url)}</style></head><body>{body_html(spec, url)}</body></html>")
    hp = outdir / "_preview.html"
    hp.write_text(page)
    png = outdir / "確認用.png"
    render_png(hp, png, W, Hh)
    im = Image.open(png).convert("RGB")
    # 縮小チェック：YouTubeの一覧・スマホでの見え方
    small = im.resize((320, 180), Image.LANCZOS)
    tiny = im.resize((168, 94), Image.LANCZOS)
    chk = Image.new("RGB", (W + 40 + 320, Hh), "#f2f2f2")
    chk.paste(im, (0, 0)); chk.paste(small, (W + 20, 20)); chk.paste(tiny, (W + 20, 220))
    chk.save(outdir / "確認用_縮小チェック.png")
    return png


def build_canvas(spec, assets, outdir):
    W, Hh = spec["size"]
    url = lambda k: "{{ASSET:" + k + "}}"
    title = H.escape(spec.get("title", "YouTubeサムネ"))
    dc = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?{font_css(spec, False)}&amp;display=swap" rel="stylesheet">
<style>
body{{margin:0}}
a{{color:#666}}a:hover{{color:#333}}
{sil_css(spec, url)}
</style>
</helmet>
{body_html(spec, url)}
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":{W},"height":{Hh}}}}}'>
class Component extends DCLogic {{
renderVals() {{
return {{}};
}}
}}
</script>
</body>
</html>
"""
    cdir = outdir / "canvas" / "project"
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "Main.dc.html").write_text(dc)
    note = ("【触り方】\n・文字：ダブルクリックで打ち替え。右のパネルで文字サイズ・色・縁取りを変更\n"
            "・位置：要素をドラッグで移動\n・人物の後ろの形：選んで背景色を変えると白フチ／黒フチ／色フチに\n"
            "・図・イラスト：選んで削除し、自分の画像を置く\n・保存：書き出しから画像で保存")
    from datetime import datetime, timezone
    cj = {"v": 3, "createdOnFiles": {"v": 1, "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
          "title": spec.get("title", "YouTubeサムネ"), "launch": {"view": "canvas"}, "pages": [],
          "boards": {"Main.dc.html": {"x": 0, "y": 0, "w": W, "h": Hh, "title": f"YouTubeサムネ {W}×{Hh}"}},
          "order": ["Main.dc.html"], "notes": {"howto": {"x": W + 80, "y": 0, "w": 420, "fill": "orange", "text": note}},
          "designSystems": []}
    (cdir / "canvas.json").write_text(json.dumps(cj, ensure_ascii=False))
    used = sorted(set(re.findall(r"\{\{ASSET:([\w]+)\}\}", dc)))
    up = {k: str(pathlib.Path(assets[k]).resolve()) for k in used}
    (outdir / "canvas" / "assets_to_upload.json").write_text(json.dumps(up, ensure_ascii=False, indent=1))


def cmd_canvas_fill(a):
    outdir, amap = pathlib.Path(a["_"][0]), json.load(open(a["_"][1]))
    p = outdir / "canvas" / "project" / "Main.dc.html"
    s = p.read_text()
    for k, v in amap.items():
        s = s.replace("{{ASSET:" + k + "}}", v)
    left = re.findall(r"\{\{ASSET:(\w+)\}\}", s)
    p.write_text(s)
    print(json.dumps({"filled": len(amap), "missing": sorted(set(left))}))


def build_pptx(spec, assets, outdir):
    from pptx import Presentation
    from pptx.util import Emu, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.oxml.ns import qn
    from lxml import etree
    PX = 9525
    px = lambda v: Emu(int(round(v * PX)))
    rgb = lambda c: RGBColor.from_string(c.lstrip("#").upper()[:6])
    W, Hh = spec["size"]
    prs = Presentation()
    prs.slide_width, prs.slide_height = px(W), px(Hh)
    s = prs.slides.add_slide(prs.slide_layouts[6])

    def pic(path, x, y, w, h, name):
        p = s.shapes.add_picture(str(path), px(x), px(y), px(w), px(h)); p.name = name

    pic(assets["background"], 0, 0, W, Hh, "背景")
    for L in spec["layers"]:
        t, name = L["type"], L.get("name", L["type"])
        if t in ("ellipse", "rect"):
            shp = s.shapes.add_shape(MSO_SHAPE.OVAL if t == "ellipse" else (MSO_SHAPE.ROUNDED_RECTANGLE if L.get("radius") else MSO_SHAPE.RECTANGLE),
                                     px(L["x"]), px(L["y"]), px(L["w"]), px(L["h"]))
            shp.name = name
            shp.fill.solid(); shp.fill.fore_color.rgb = rgb(L.get("fill", "#ffffff"))
            if L.get("stroke"):
                shp.line.color.rgb = rgb(L["stroke"]); shp.line.width = Pt(L.get("stroke_w", 6) * 0.75)
            else:
                shp.line.fill.background()
        elif t == "image":
            pic(assets[L["_id"]], L["x"], L["y"], L["w"], L["h"], name)
        elif t == "person":
            sl = L.get("silhouette")
            if sl is not None:
                pts = sl["_poly"]
                fb = s.shapes.build_freeform(px(pts[0][0]), px(pts[0][1]), scale=1.0)
                fb.add_line_segments([(px(x), px(y)) for x, y in pts[1:]], close=True)
                f = fb.convert_to_shape(); f.name = "人物の後ろの形（色を変えられる）"
                f.fill.solid(); f.fill.fore_color.rgb = rgb(sl["color"]); f.line.fill.background()
            pic(assets[L["_id"]], L["x"], L["y"], L["w"], L["h"], name)
        elif t == "arrow":
            hp = outdir / f"_arrow_{L['_id']}.html"
            pad = L.get("width", 9) * 2
            hp.write_text(f"<html><body style='margin:0;background:transparent;padding:{pad}px'>{arrow_svg(L, False)}</body></html>")
            ap = outdir / "assets" / f"{L['_id']}_arrow.png"
            render_png(hp, ap, L["w"] + 2 * pad, L["h"] + 2 * pad, transparent=True, scale=3)
            pic(ap, L["x"] - pad, L["y"] - pad, L["w"] + 2 * pad, L["h"] + 2 * pad, name)
        elif t == "text":
            fam = FONTS[L.get("font", spec.get("font", "noto-black"))]["family"]
            align = L.get("align", "left")
            # 崩れ防止：文字枠を見えない範囲まで広げる（別のフォントに置き換わっても折り返さない）
            ext = 700
            x, w = L["x"], L["w"]
            if align == "left":
                w += ext
            elif align == "right":
                x -= ext; w += ext
            else:
                x -= ext; w += 2 * ext
            lines = L.get("lines") or [L["runs"]]
            hsum = sum(round(max(r["size"] for r in rs) * L.get("line_gap", 1.08)) for rs in lines) + 20
            tb = s.shapes.add_textbox(px(x), px(L["y"]), px(w), px(hsum)); tb.name = name
            tf = tb.text_frame
            tf.word_wrap = False; tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.vertical_anchor = MSO_ANCHOR.TOP
            for li, runs in enumerate(lines):
                p = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
                p.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[align]
                p.line_spacing = L.get("line_gap", 1.08) * 0.92
                for r in runs:
                    rr = p.add_run(); rr.text = r["t"]
                    ft = rr.font; ft.size = Pt(r["size"] * 0.75); ft.bold = True; ft.name = fam
                    ft.color.rgb = rgb(r.get("color", "#ffffff"))
                    rPr = rr._r.get_or_add_rPr()
                    if r.get("stroke"):
                        ln = etree.Element(qn("a:ln"), w=str(int(r.get("stroke_w", 8) * 1.2 * PX)))
                        sf = etree.SubElement(ln, qn("a:solidFill")); etree.SubElement(sf, qn("a:srgbClr"), val=r["stroke"].lstrip("#").upper())
                        etree.SubElement(ln, qn("a:round"))
                        rPr.find(qn("a:solidFill")).addprevious(ln)
                    etree.SubElement(rPr, qn("a:ea"), typeface=fam)
            if L.get("rotate"):
                tb.rotation = L["rotate"]
    p = outdir / "Canva取り込み用.pptx"
    prs.save(p)
    return p


def cmd_build(a):
    spec_path, outdir = a["_"]
    outdir = pathlib.Path(outdir).resolve(); outdir.mkdir(parents=True, exist_ok=True)
    spec = load_spec(spec_path)
    assets = prepare_assets(spec, outdir)
    png = build_preview(spec, assets, outdir)
    build_canvas(spec, assets, outdir)
    pp = build_pptx(spec, assets, outdir)
    for f in outdir.glob("_*.html"):
        f.unlink()
    print(json.dumps({"preview": str(png), "check": str(outdir / "確認用_縮小チェック.png"), "pptx": str(pp),
                      "canvas_dir": str(outdir / "canvas"), "assets_to_upload": str(outdir / "canvas" / "assets_to_upload.json")},
                     ensure_ascii=False, indent=1))


def parse(argv):
    a, pos, i = {}, [], 0
    while i < len(argv):
        if argv[i].startswith("--"):
            a[argv[i]] = argv[i + 1]; i += 2
        else:
            pos.append(argv[i]); i += 1
    a["_"] = pos
    return a


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); sys.exit(0)
    cmd = sys.argv[1].replace("-", "_")
    fn = globals().get("cmd_" + cmd)
    if not fn:
        sys.exit(f"知らないコマンドです: {sys.argv[1]}\n" + __doc__)
    fn(parse(sys.argv[2:]))
