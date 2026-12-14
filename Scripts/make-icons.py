#!/usr/bin/env python3
"""アプリアイコンと書類アイコンを元画像（1024×1024）から作る。

使い方: python3 Scripts/make-icons.py [元画像]   （既定は Support/Icon/AppIcon-source.png）
必要なもの: Pillow、iconutil（macOS 標準）

作るもの:
- App/Resources/Assets.xcassets/AppIcon.appiconset   iPad は 1024 の1枚（不透明）、Mac は角丸＋余白つきの各サイズ
- App/Resources/DocumentIcon.icns                   .musicmemo の書類アイコン（Mac）
- App/Resources/DocumentIcon-*.png                  同じく iPad 用（CFBundleTypeIconFiles）
"""
import json, os, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "Support/Icon/AppIcon-source.png")
RES = os.path.join(ROOT, "App/Resources")
XCA = os.path.join(RES, "Assets.xcassets")
APPICON = os.path.join(XCA, "AppIcon.appiconset")

src = Image.open(SRC).convert("RGBA")
assert src.size == (1024, 1024), "元画像は 1024×1024"
flat = Image.new("RGB", src.size, "white")
flat.paste(src, mask=src.split()[3])


def squircle_mask(size, radius_ratio=0.225, scale=4):
    s = size * scale
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * radius_ratio), fill=255)
    return m.resize((size, size), Image.LANCZOS)


def mac_icon():
    """macOS の作法：1024 の中に 824 の角丸、うっすら影。"""
    canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    body = 824
    off = (1024 - body) // 2
    shadow = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sm = Image.new("L", (1024, 1024), 0)
    sm.paste(squircle_mask(body), (off, off + 10))
    shadow.putalpha(sm.point(lambda v: v * 0.30).filter(ImageFilter.GaussianBlur(12)))
    canvas.alpha_composite(shadow)
    face = flat.resize((body, body), Image.LANCZOS).convert("RGBA")
    face.putalpha(squircle_mask(body))
    canvas.alpha_composite(face, (off, off))
    return canvas


def document_icon():
    """白い紙（右上を折り返し）の中に、アイコンの絵柄を置く。"""
    S = 4
    W = 1024 * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    pw, ph = int(W * 0.70), int(W * 0.90)
    x0, y0 = (W - pw) // 2, (W - ph) // 2
    x1, y1 = x0 + pw, y0 + ph
    fold = int(pw * 0.26)
    page = [(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)]
    # 影
    sh = Image.new("L", (W, W), 0)
    ImageDraw.Draw(sh).polygon([(x, y + 6 * S) for x, y in page], fill=90)
    sh = sh.filter(ImageFilter.GaussianBlur(10 * S))
    img.paste((0, 0, 0, 255), mask=sh)
    d = ImageDraw.Draw(img)
    line = (200, 202, 206, 255)
    d.polygon(page, fill=(255, 255, 255, 255))
    d.line(page + [page[0]], fill=line, width=3 * S, joint="curve")
    flap = [(x1 - fold, y0), (x1 - fold, y0 + fold), (x1, y0 + fold)]
    d.polygon(flap, fill=(228, 230, 234, 255))
    d.line(flap + [flap[0]], fill=line, width=3 * S, joint="curve")
    # 絵柄（白地は紙と同じなので、そのまま乗せる）
    art = int(pw * 0.92)
    a = src.resize((art, art), Image.LANCZOS)
    img.alpha_composite(a, ((W - art) // 2, y0 + (ph - art) // 2 + int(ph * 0.03)))
    return img.resize((1024, 1024), Image.LANCZOS)


def save_resized(im, size, path):
    im.resize((size, size), Image.LANCZOS).save(path)


# --- アセットカタログ ---
shutil.rmtree(APPICON, ignore_errors=True)
os.makedirs(APPICON)
with open(os.path.join(XCA, "Contents.json"), "w") as f:
    json.dump({"info": {"author": "xcode", "version": 1}}, f, indent=2)

images = []
flat.save(os.path.join(APPICON, "ios-1024.png"))
images.append({"filename": "ios-1024.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"})
mac = mac_icon()
for pt in (16, 32, 128, 256, 512):
    for scale in (1, 2):
        px = pt * scale
        name = f"mac-{pt}@{scale}x.png"
        save_resized(mac, px, os.path.join(APPICON, name))
        images.append({"filename": name, "idiom": "mac", "scale": f"{scale}x", "size": f"{pt}x{pt}"})
with open(os.path.join(APPICON, "Contents.json"), "w") as f:
    json.dump({"images": images, "info": {"author": "xcode", "version": 1}}, f, indent=2)

# --- 書類アイコン ---
doc = document_icon()
with tempfile.TemporaryDirectory() as tmp:
    iconset = os.path.join(tmp, "DocumentIcon.iconset")
    os.makedirs(iconset)
    for pt in (16, 32, 128, 256, 512):
        save_resized(doc, pt, os.path.join(iconset, f"icon_{pt}x{pt}.png"))
        save_resized(doc, pt * 2, os.path.join(iconset, f"icon_{pt}x{pt}@2x.png"))
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", os.path.join(RES, "DocumentIcon.icns")], check=True)
for px in (64, 320):
    save_resized(doc, px, os.path.join(RES, f"DocumentIcon-{px}.png"))
doc.save(os.path.join(ROOT, "Support/Icon/DocumentIcon-preview.png"))
print("done")
