"""Render a 9:16 UGC style ad for Newton FX Academy.

Frames are drawn with Pillow and piped to ffmpeg. A soft music bed is
synthesized with numpy so the file has no third party audio.

Usage: python3 render.py [output.mp4]
"""
import math
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OUT = sys.argv[1] if len(sys.argv) > 1 else "newtonfx_ugc_ad.mp4"

FONT_DIR = "/usr/share/fonts/opentype/inter/"
def font(weight, size):
    return ImageFont.truetype(FONT_DIR + f"Inter-{weight}.otf", size)

BG = (11, 14, 20)
CARD = (22, 27, 36)
GREEN = (38, 214, 129)
RED = (240, 82, 82)
GOLD = (232, 190, 92)
WHITE = (245, 247, 250)
MUTED = (150, 160, 175)

# Scenes: (start, end, kind, caption lines)
SCENES = [
    (0.0, 3.2, "hook", ["I used to trade", "with no plan."]),
    (3.2, 6.6, "brand", ["Then I joined", "Newton FX Academy."]),
    (6.6, 10.4, "course", ["The course is", "Forex and Crypto", "Trading Mastery."]),
    (10.4, 14.6, "chart", ["It starts with the basics", "and builds step by step."]),
    (14.6, 19.0, "list", ["Read charts.", "Plan every trade.", "Manage your risk."]),
    (19.0, 23.0, "quote", ["Your skills.", "Your confidence.", "Your edge."]),
    (23.0, 28.0, "end", []),
]
DURATION = SCENES[-1][1]

rng = np.random.default_rng(7)
CANDLES = []
price = 100.0
for i in range(26):
    o = price
    c = o + rng.normal(0.35, 1.6)
    hi = max(o, c) + abs(rng.normal(0, 0.8))
    lo = min(o, c) - abs(rng.normal(0, 0.8))
    CANDLES.append((o, hi, lo, c))
    price = c


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def handheld(t):
    """Small drift so the frame feels filmed on a phone."""
    return (int(6 * math.sin(t * 1.3) + 3 * math.sin(t * 3.7)),
            int(5 * math.cos(t * 1.1) + 2 * math.sin(t * 4.3)))


def centered(draw, y, text, f, fill):
    w = draw.textlength(text, font=f)
    draw.text(((W - w) / 2, y), text, font=f, fill=fill)


def caption(img, lines, local_t, y_center=1340):
    """TikTok style captions: white bold with dark plate, pop in line by line."""
    f = font("ExtraBold", 74)
    d = ImageDraw.Draw(img)
    lh = 102
    y0 = y_center - lh * len(lines) / 2
    for i, line in enumerate(lines):
        p = ease((local_t - 0.15 - i * 0.35) / 0.25)
        if p <= 0:
            continue
        tw = d.textlength(line, font=f)
        x = (W - tw) / 2
        y = y0 + i * lh + (1 - p) * 30
        pad = 22
        plate = Image.new("RGBA", img.size, (0, 0, 0, 0))
        pd = ImageDraw.Draw(plate)
        pd.rounded_rectangle((x - pad, y - 8, x + tw + pad, y + 88), 18,
                             fill=(0, 0, 0, int(170 * p)))
        img.alpha_composite(plate)
        d = ImageDraw.Draw(img)
        d.text((x, y), line, font=f, fill=WHITE + (int(255 * p),))


def phone_ui(img, t):
    """Recording overlay: REC dot and timer, like a front camera clip."""
    d = ImageDraw.Draw(img)
    if int(t * 2) % 2 == 0:
        d.ellipse((64, 84, 92, 112), fill=RED)
    d.text((108, 78), f"REC  00:{int(t):02d}", font=font("SemiBold", 34), fill=WHITE)
    d.text((W - 360, 78), "newtonfxacademy.com", font=font("Medium", 30), fill=MUTED)


def draw_chart(d, box, n_visible, highlight=False):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 28, fill=CARD)
    for k in range(1, 5):
        gy = y0 + (y1 - y0) * k / 5
        d.line((x0 + 30, gy, x1 - 30, gy), fill=(40, 46, 58), width=2)
    vals = [v for c in CANDLES for v in c]
    lo_v, hi_v = min(vals), max(vals)
    def py(v):
        return y1 - 50 - (v - lo_v) / (hi_v - lo_v) * (y1 - y0 - 100)
    cw = (x1 - x0 - 80) / len(CANDLES)
    n_full = int(n_visible)
    for i, (o, hi, lo, c) in enumerate(CANDLES[: n_full + 1]):
        frac = 1.0 if i < n_full else n_visible - n_full
        if frac <= 0:
            break
        cx = x0 + 40 + cw * (i + 0.5)
        col = GREEN if c >= o else RED
        cc = o + (c - o) * frac
        d.line((cx, py(hi), cx, py(lo)), fill=col, width=4)
        top, bot = sorted((py(o), py(cc)))
        d.rectangle((cx - cw * 0.3, top, cx + cw * 0.3, max(bot, top + 4)), fill=col)
    if highlight:
        # Risk plan overlay: entry, stop, target lines
        ey = py(CANDLES[14][3])
        d.line((x0 + 30, ey, x1 - 30, ey), fill=WHITE, width=3)
        d.line((x0 + 30, ey + 90, x1 - 30, ey + 90), fill=RED, width=3)
        d.line((x0 + 30, ey - 180, x1 - 30, ey - 180), fill=GREEN, width=3)
        f = font("SemiBold", 30)
        d.text((x1 - 170, ey - 42), "ENTRY", font=f, fill=WHITE)
        d.text((x1 - 170, ey + 48), "STOP", font=f, fill=RED)
        d.text((x1 - 170, ey - 222), "TARGET", font=f, fill=GREEN)


def logo(d, cx, cy, scale=1.0, alpha=255):
    f = font("Black", int(120 * scale))
    tw = d.textlength("NFX", font=f)
    d.text((cx - tw / 2, cy - 70 * scale), "NFX", font=f, fill=GOLD + (alpha,))
    f2 = font("SemiBold", int(40 * scale))
    centered(d, cy + 80 * scale, "NEWTON FX ACADEMY", f2, WHITE + (alpha,))


def background(t):
    img = Image.new("RGBA", (W, H), BG + (255,))
    # soft moving glow, like a lit room behind the phone
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gx = W / 2 + 220 * math.sin(t * 0.4)
    gd.ellipse((gx - 520, 300, gx + 520, 1340), fill=(30, 90, 70, 120))
    gd.ellipse((W - gx - 420, 900, W - gx + 420, 1800), fill=(90, 70, 30, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    img.alpha_composite(glow)
    return img


def frame(t):
    img = background(t)
    d = ImageDraw.Draw(img)
    for start, end, kind, lines in SCENES:
        if start <= t < end:
            lt = t - start
            break
    else:
        start, end, kind, lines = SCENES[-1]
        lt = t - start

    if kind == "hook":
        # messy chart, red candles, scribbles
        draw_chart(d, (90, 360, W - 90, 1040), min(26, 4 + lt * 9))
        d.text((130, 400), "EURUSD  1H", font=font("Bold", 36), fill=MUTED)
    elif kind == "brand":
        p = ease(lt / 0.6)
        logo(d, W / 2, 680, 0.8 + 0.2 * p, int(255 * p))
    elif kind == "course":
        p = ease(lt / 0.5)
        y = 380 + (1 - p) * 80
        d.rounded_rectangle((110, y, W - 110, y + 620), 34, fill=CARD)
        d.rounded_rectangle((110, y, W - 110, y + 250), 34, fill=(28, 60, 48))
        d.text((160, y + 60), "NFX", font=font("Black", 110), fill=GOLD)
        d.text((160, y + 290), "Forex and Crypto", font=font("Bold", 56), fill=WHITE)
        d.text((160, y + 360), "Trading Mastery", font=font("Bold", 56), fill=WHITE)
        d.text((160, y + 460), "Online course", font=font("Medium", 38), fill=MUTED)
        bw = (W - 320) * ease((lt - 0.6) / 2.4)
        d.rounded_rectangle((160, y + 540, W - 160, y + 556), 8, fill=(45, 52, 64))
        d.rounded_rectangle((160, y + 540, 160 + max(bw, 16), y + 556), 8, fill=GREEN)
    elif kind == "chart":
        draw_chart(d, (90, 360, W - 90, 1040), 26, highlight=lt > 1.4)
        steps = ["Basics", "Structure", "Execution"]
        for i, s in enumerate(steps):
            p = ease((lt - 0.3 - i * 0.4) / 0.4)
            x = 120 + i * 290
            d.rounded_rectangle((x, 220, x + 260, 300), 40,
                                fill=(GREEN if p > 0.99 else (45, 52, 64)) + (255,))
            centered_x = x + (260 - d.textlength(s, font=font("Bold", 34))) / 2
            d.text((centered_x, 240), s, font=font("Bold", 34),
                   fill=(BG if p > 0.99 else WHITE))
    elif kind == "list":
        items = ["Read charts", "Plan every trade", "Manage your risk"]
        for i, s in enumerate(items):
            p = ease((lt - 0.15 - i * 0.35) / 0.3)
            y = 420 + i * 190
            x = 110 - (1 - p) * 60
            d.rounded_rectangle((x, y, W - 110, y + 150), 30, fill=CARD)
            d.ellipse((x + 40, y + 45, x + 100, y + 105), fill=GREEN)
            d.line((x + 55, y + 76, x + 67, y + 90, x + 87, y + 60), fill=BG, width=8)
            d.text((x + 140, y + 46), s, font=font("Bold", 52), fill=WHITE)
        lines = []  # list itself is the caption here
    elif kind == "quote":
        p = ease(lt / 0.6)
        logo(d, W / 2, 640, 0.9, int(255 * p))
    elif kind == "end":
        p = ease(lt / 0.5)
        logo(d, W / 2, 520, 1.0, int(255 * p))
        d.rounded_rectangle((140, 860, W - 140, 980), 60, fill=GREEN)
        centered(d, 888, "newtonfxacademy.com", font("ExtraBold", 56), BG)
        centered(d, 1040, "Forex and Crypto Trading Mastery", font("SemiBold", 44), WHITE)
        centered(d, 1110, "Online course. Learn from the ground up.", font("Medium", 38), MUTED)
        disc = ["Trading forex and crypto involves risk of loss.",
                "Educational content only. Not financial advice.",
                "Results vary."]
        for i, s in enumerate(disc):
            centered(d, 1640 + i * 46, s, font("Medium", 30), MUTED)

    if lines:
        caption(img, lines, lt)
    phone_ui(img, t)

    # handheld drift: shift the whole frame a few pixels
    dx, dy = handheld(t)
    shifted = Image.new("RGBA", (W, H), BG + (255,))
    shifted.paste(img, (dx, dy))
    return shifted.convert("RGB")


def music(path, seconds, sr=44100):
    """Calm minor key pad with a soft kick, low in the mix."""
    t = np.arange(int(seconds * sr)) / sr
    out = np.zeros_like(t)
    bpm = 96
    beat = 60 / bpm
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63),
              (196.0, 246.94, 293.66), (164.81, 207.65, 246.94)]
    bar = beat * 4
    for idx in range(int(seconds / bar) + 1):
        notes = chords[idx % 4]
        s, e = int(idx * bar * sr), int(min((idx + 1) * bar, seconds) * sr)
        if s >= len(t):
            break
        tt = t[s:e] - idx * bar
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.4)
        for f in notes:
            out[s:e] += 0.05 * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt))
    for k in range(int(seconds / beat)):
        s = int(k * beat * sr)
        n = min(int(0.25 * sr), len(t) - s)
        tt = np.arange(n) / sr
        out[s:s + n] += 0.35 * np.sin(2 * np.pi * (50 + 60 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
    fade = np.minimum(1, np.minimum(t / 1.0, (seconds - t) / 1.5))
    out = np.tanh(out * 1.4) * fade * 0.6
    data = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


def main():
    wav = OUT + ".wav"
    music(wav, DURATION)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-movflags", "+faststart", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(DURATION * FPS)):
        proc.stdin.write(frame(i / FPS).tobytes())
    proc.stdin.close()
    proc.wait()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
