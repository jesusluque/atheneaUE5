# Copyright (c) 2026 jesus luque.
# The frame rate measured live, drawn over a shot's Movie Render Queue frames:
# a counter (refreshed every 8 frames, as a game's), the GPU frame time, the
# rate along the whole shot with a cursor, and a caption.
#   python3 fps_overlay.py CSV FRAMES_DIR OUT_DIR "CAPTION" [--loop N]
# CSV: the shot's -game run under UE's CSV profiler with fixed steps
# (-benchmark -fps=30: row k + 1 is the shot's frame k; row 0 is the load).
# --loop N: the run played the shot looping, N frames a loop; each frame's
# rate is then the median over the loops after the first (whose pages and
# caches are still filling). A frame's rate is its frames over the wall
# time of the 61 rows around it (two seconds: frames come in bursts closed
# by a stall, and a shorter window counts a burst as hundreds a second).
# Writes OUT_DIR/NNNN.png and OUT_DIR/fps.json, and prints the median.
# Needs Pillow; the fonts are macOS's Helvetica (else Pillow's own).
import csv, json, os, statistics, sys
from PIL import Image, ImageDraw, ImageFont

argv = [a for a in sys.argv[1:]]
loop = 0
if "--loop" in argv:
    i = argv.index("--loop")
    loop = int(argv[i + 1])
    del argv[i:i + 2]
csv_path, src, dst, caption = argv[0], argv[1], argv[2], argv[3]
os.makedirs(dst, exist_ok=True)

csv.field_size_limit(sys.maxsize)
rows = list(csv.reader(open(csv_path)))
head = rows[0]
fi, gi = head.index("FrameTime"), head.index("GPUTime")


def number(r, i):
    try:
        float(r[i])
        return True
    except (ValueError, IndexError):
        return False


data = [r for r in rows[1:] if number(r, fi) and number(r, gi)]
ft = [float(r[fi]) for r in data]
gpu = [float(r[gi]) for r in data]
frames = sorted(f for f in os.listdir(src) if f.endswith(".png"))
n = len(frames)


def at(k):
    a, b = max(1, k - 30), min(len(ft), k + 31)
    return (b - a) / (sum(ft[a:b]) / 1000.0), statistics.median(gpu[a:b])


table = []
for f in range(n):
    if loop:
        ks = [1 + f + j * loop for j in range(1, (len(ft) - 1) // loop + 1) if 1 + f + j * loop < len(ft)]
        ks = ks or [1 + f]
        fps = statistics.median(at(k)[0] for k in ks)
        g = statistics.median(at(k)[1] for k in ks)
    else:
        fps, g = at(min(1 + f, len(ft) - 1))
    table.append({"f": f, "fps": round(fps, 1), "gpu": round(g, 1)})
json.dump(table, open(os.path.join(dst, "fps.json"), "w"))

w, h = Image.open(os.path.join(src, frames[0])).size
s = h / 1080.0


def font(size, bold=False):
    try:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", max(8, round(size * s)), index=1 if bold else 0)
    except OSError:
        return ImageFont.load_default()


big, mid, small = font(64, True), font(28), font(24)
gx, gy, gw, gh = 40 * s, 150 * s, 360 * s, 126 * s
top = max(90.0, 30.0 * (int(max(t["fps"] for t in table) / 30.0) + 1))
top = min(top, 360.0)


def colour(fps):
    return (110, 220, 120) if fps >= 30 else (240, 200, 80) if fps >= 15 else (240, 110, 90)


for i, name in enumerate(frames):
    im = Image.open(os.path.join(src, name)).convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    k = i // 8 * 8
    fps, g = table[k]["fps"], table[k]["gpu"]
    d.rounded_rectangle((24 * s, 24 * s, 416 * s, 300 * s), 14 * s, fill=(0, 0, 0, 150))
    d.text((40 * s, 32 * s), "%d" % round(fps), font=big, fill=colour(fps) + (255,))
    d.text((40 * s + d.textlength("%d" % round(fps), font=big) + 12 * s, 62 * s), "FPS", font=mid, fill=(255, 255, 255, 230))
    d.text((40 * s, 108 * s), "GPU %.1f ms" % g, font=mid, fill=(255, 255, 255, 200))
    step = 30 if top <= 120 else 60
    for y in range(step, int(top) + 1, step):
        yy = gy + gh - gh * y / top
        d.line((gx, yy, gx + gw, yy), fill=(255, 255, 255, 60), width=1)
        d.text((gx + gw - 40 * s, yy - 26 * s), str(y), font=small, fill=(255, 255, 255, 110))
    pts = [(gx + gw * j / max(n - 1, 1), gy + gh - gh * min(table[j]["fps"], top) / top) for j in range(n)]
    d.line(pts, fill=(255, 255, 255, 220), width=max(1, round(2 * s)))
    cx = gx + gw * i / max(n - 1, 1)
    d.line((cx, gy, cx, gy + gh), fill=colour(fps) + (255,), width=max(1, round(3 * s)))
    tw = d.textlength(caption, font=small)
    d.rounded_rectangle((24 * s, h - 64 * s, 24 * s + tw + 32 * s, h - 22 * s), 10 * s, fill=(0, 0, 0, 150))
    d.text((40 * s, h - 58 * s), caption, font=small, fill=(255, 255, 255, 230))
    Image.alpha_composite(im, ov).convert("RGB").save(os.path.join(dst, "%04d.png" % i))
f = [t["fps"] for t in table]
print("%d frames; fps median %.1f, min %.1f; GPU median %.1f ms" % (n, statistics.median(f), min(f), statistics.median(t["gpu"] for t in table)))
