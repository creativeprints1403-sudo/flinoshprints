"""Bolt & Momo cartoon Shorts for the kids' channel: Bolt the robot and Momo the owl.

Usage: python3 scripts/make_kids_shorts.py scripts/kids-episodes.json out_dir [episode_id ...]

Renders 1080x1920 30 fps mp4s with animated scenes, a cheerful music bed and, when the free
Kokoro voice model is present (KIDS_KOKORO_DIR, default models/kokoro), real character voices.
Without the model it falls back to cartoon talk blips.

Episode fields: id, title, series, scene (park, space, ocean, night, farm), beats, end.
Beat fields: who (bolt or momo), say, optional voice (what is spoken if it differs from the
caption), dur (minimum seconds), prop ({"items": [emoji or "@bolt"/"@momo"], "labels": [...],
"marks": [...]}, or {"countdown": 3, "items": [...]} for a "can you guess?" timer).
Everything here is free: Pillow, numpy, ffmpeg and Kokoro (Apache 2.0).
"""
import json, math, os, re, subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
CHANNEL = os.environ.get("KIDS_CHANNEL_NAME", "Bolt & Momo")
FONT = str(ROOT / "assets/fonts/Outfit-Bold.ttf")
FONT_R = str(ROOT / "assets/fonts/Outfit-Regular.ttf")
FONT_HI = str(ROOT / "assets/fonts/Baloo2-Variable.ttf")  # Hindi (Devanagari) and Latin
LANG = "en"  # set per episode by render()
TEXT = {
    "en": {"more": "More fun with {}!", "end": "Great job, friend!", "names": ["Bolt", "Momo"]},
    "hi": {"more": "बोल्ट और मोमो के साथ और मज़ा!", "end": "शाबाश, दोस्त!", "names": ["बोल्ट", "मोमो"]},
}
EMOJI = next((p for p in ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
                          "/usr/share/fonts/noto/NotoColorEmoji.ttf") if os.path.exists(p)),
             "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
NAVY = (20, 34, 64)
ORANGE = (255, 159, 28)
BOLT_C = (38, 198, 218)
MOMO_C = (150, 105, 200)

_fonts = {}
def font(size, bold=True):
    key = (size, bold, LANG)
    if key not in _fonts:
        if LANG == "hi":
            f = ImageFont.truetype(FONT_HI, size)
            f.set_variation_by_name("ExtraBold" if bold else "Medium")
        else:
            f = ImageFont.truetype(FONT if bold else FONT_R, size)
        _fonts[key] = f
    return _fonts[key]

_emoji_cache = {}
def emoji(ch, size):
    key = (ch, size)
    if key not in _emoji_cache:
        f = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA", (220, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
        im = im.crop(im.getbbox())
        s = size / max(im.size)
        _emoji_cache[key] = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    return _emoji_cache[key]

# ---------------------------------------------------------------- characters
SS = 3  # supersample factor for smooth edges

def robot(eyes="open", mouth="smile"):
    w, h = 420 * SS, 520 * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = SS
    teal, teal_d = (38, 198, 218), (22, 150, 170)
    # antenna
    d.line([(210 * s, 40 * s), (210 * s, 95 * s)], fill=(90, 100, 120), width=10 * s)
    d.ellipse([186 * s, 8 * s, 234 * s, 56 * s], fill=(255, 214, 60), outline=(230, 170, 20), width=4 * s)
    # head
    d.rounded_rectangle([40 * s, 90 * s, 380 * s, 330 * s], radius=70 * s, fill=teal, outline=teal_d, width=8 * s)
    # ears
    d.rounded_rectangle([14 * s, 170 * s, 50 * s, 250 * s], radius=14 * s, fill=teal_d)
    d.rounded_rectangle([370 * s, 170 * s, 406 * s, 250 * s], radius=14 * s, fill=teal_d)
    # face screen
    d.rounded_rectangle([78 * s, 128 * s, 342 * s, 296 * s], radius=50 * s, fill=(24, 36, 66))
    glow = (120, 245, 255)
    if eyes == "open":
        for cx in (160, 260):
            d.ellipse([(cx - 26) * s, 168 * s, (cx + 26) * s, 230 * s], fill=glow)
            d.ellipse([(cx - 6) * s, 178 * s, (cx + 10) * s, 196 * s], fill=(255, 255, 255))
    else:
        for cx in (160, 260):
            d.arc([(cx - 28) * s, 180 * s, (cx + 28) * s, 225 * s], 200, 340, fill=glow, width=10 * s)
    # cheeks
    for cx in (118, 302):
        d.ellipse([(cx - 16) * s, 232 * s, (cx + 16) * s, 252 * s], fill=(255, 120, 150))
    if mouth == "open":
        d.ellipse([186 * s, 238 * s, 234 * s, 278 * s], fill=glow)
    else:
        d.arc([180 * s, 222 * s, 240 * s, 268 * s], 20, 160, fill=glow, width=9 * s)
    # neck + body
    d.rectangle([180 * s, 328 * s, 240 * s, 350 * s], fill=(90, 100, 120))
    d.rounded_rectangle([100 * s, 345 * s, 320 * s, 500 * s], radius=50 * s, fill=teal, outline=teal_d, width=8 * s)
    # chest heart light
    hx, hy = 210 * s, 420 * s
    r = 16 * s
    d.ellipse([hx - 2 * r, hy - r - r // 2, hx, hy + r // 2], fill=(255, 90, 120))
    d.ellipse([hx, hy - r - r // 2, hx + 2 * r, hy + r // 2], fill=(255, 90, 120))
    d.polygon([(hx - 2 * r + 2 * s, hy), (hx + 2 * r - 2 * s, hy), (hx, hy + 2 * r)], fill=(255, 90, 120))
    # arms
    d.rounded_rectangle([60 * s, 370 * s, 105 * s, 460 * s], radius=22 * s, fill=teal_d)
    d.rounded_rectangle([315 * s, 370 * s, 360 * s, 460 * s], radius=22 * s, fill=teal_d)
    return im.resize((w // SS, h // SS), Image.LANCZOS)

def owl(eyes="open", mouth="closed"):
    w, h = 420 * SS, 520 * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = SS
    body, body_d, belly = (150, 105, 200), (115, 75, 165), (235, 215, 250)
    # ear tufts
    d.polygon([(95 * s, 150 * s), (120 * s, 40 * s), (180 * s, 120 * s)], fill=body_d)
    d.polygon([(325 * s, 150 * s), (300 * s, 40 * s), (240 * s, 120 * s)], fill=body_d)
    # body
    d.ellipse([60 * s, 80 * s, 360 * s, 500 * s], fill=body, outline=body_d, width=8 * s)
    d.ellipse([120 * s, 270 * s, 300 * s, 480 * s], fill=belly)
    for i, y in enumerate((320, 370, 420)):
        for x in (170, 210, 250)[: 3 - (i == 2)]:
            xx = x + (20 if i == 2 else 0)
            d.arc([(xx - 16) * s, (y - 10) * s, (xx + 16) * s, (y + 14) * s], 20, 160, fill=(200, 175, 230), width=5 * s)
    # wings
    d.ellipse([30 * s, 240 * s, 110 * s, 420 * s], fill=body_d)
    d.ellipse([310 * s, 240 * s, 390 * s, 420 * s], fill=body_d)
    # eyes
    for cx in (155, 265):
        d.ellipse([(cx - 58) * s, 130 * s, (cx + 58) * s, 246 * s], fill=(255, 255, 255), outline=(255, 200, 80), width=8 * s)
        if eyes == "open":
            d.ellipse([(cx - 28) * s, 160 * s, (cx + 28) * s, 216 * s], fill=(30, 30, 50))
            d.ellipse([(cx - 14) * s, 168 * s, (cx + 2) * s, 184 * s], fill=(255, 255, 255))
        else:
            d.arc([(cx - 32) * s, 165 * s, (cx + 32) * s, 210 * s], 200, 340, fill=(30, 30, 50), width=9 * s)
    # beak
    if mouth == "open":
        d.polygon([(190 * s, 236 * s), (230 * s, 236 * s), (210 * s, 262 * s)], fill=(255, 150, 40))
        d.polygon([(195 * s, 268 * s), (225 * s, 268 * s), (210 * s, 285 * s)], fill=(230, 120, 30))
    else:
        d.polygon([(190 * s, 236 * s), (230 * s, 236 * s), (210 * s, 275 * s)], fill=(255, 150, 40))
    # feet
    for cx in (170, 250):
        for dx in (-16, 0, 16):
            d.ellipse([(cx + dx - 10) * s, 488 * s, (cx + dx + 10) * s, 512 * s], fill=(255, 150, 40))
    return im.resize((w // SS, h // SS), Image.LANCZOS)

SPRITES = {}
def sprite(who, eyes, mouth):
    key = (who, eyes, mouth)
    if key not in SPRITES:
        SPRITES[key] = (robot if who == "bolt" else owl)(eyes, mouth)
    return SPRITES[key]


def rounded(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)

def wrap(text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if f.getlength(t) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines

def ease_out_back(t):
    c1, c3 = 1.70158, 2.70158
    t = min(max(t, 0), 1)
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

# ---------------------------------------------------------------- props
def draw_prop(frame, prop, t):
    """prop: {"items": ["🐱", ...], "labels": [...], "marks": ["✅"...]}"""
    panel = (90, 470, 990, 1000)
    d = ImageDraw.Draw(frame)
    rounded(d, panel, 50, fill=(255, 255, 255, 235), outline=(255, 255, 255), width=6)
    items = prop.get("items", [])
    labels = prop.get("labels", [])
    marks = prop.get("marks", [])
    n = max(1, len(items))
    size = {1: 300, 2: 250, 3: 210, 4: 170}.get(n, 140)
    gap = (panel[2] - panel[0]) / n
    cy = 700 if labels or marks else 735
    for i, ch in enumerate(items):
        k = ease_out_back(t * 3 - i * 0.35)
        if k <= 0.01:
            continue
        if ch.startswith("@"):
            sp = sprite(ch[1:], "open", "smile" if ch == "@bolt" else "closed")
            sc = size * 1.25 * k / sp.height
            em = sp.resize((max(1, int(sp.width * sc)), max(1, int(sp.height * sc))), Image.LANCZOS)
        else:
            em = emoji(ch, max(4, int(size * k)))
        cx = panel[0] + gap * (i + 0.5)
        frame.alpha_composite(em, (int(cx - em.width / 2), int(cy - em.height / 2)))
        if i < len(marks) and marks[i] and t * 3 - i * 0.35 > 1.2:
            mk = emoji(marks[i], 90)
            frame.alpha_composite(mk, (int(cx + size * 0.25), int(cy + size * 0.15)))
        if i < len(labels) and labels[i] and k > 0.6:
            f = font(54)
            tw = f.getlength(labels[i])
            d.text((cx - tw / 2, cy + size / 2 + 40), labels[i], font=f, fill=NAVY)


def tone(freq, dur, kind="sine", vol=0.2):
    t = np.arange(int(SR * dur)) / SR
    if kind == "square":
        w = np.sign(np.sin(2 * np.pi * freq * t)) * 0.5
    elif kind == "tri":
        w = 2 * np.abs(2 * ((t * freq) % 1) - 1) - 1
    else:
        w = np.sin(2 * np.pi * freq * t)
    env = np.minimum(1, t / 0.01) * np.exp(-t * 6)
    return w * env * vol


# ---------------------------------------------------------------- voices
SR = 44100
KOKORO = Path(os.environ.get("KIDS_KOKORO_DIR", ROOT / "models" / "kokoro"))
KOKORO_VOICES = ["af", "af_bella", "af_nicole", "af_sarah", "af_sky", "am_adam",
                 "am_michael", "bf_emma", "bf_isabella", "bm_george", "bm_lewis"]
# voice, pitch factor (cartoon lift), speaking speed
CAST = {"bolt": ("am_michael", 1.10, 1.05), "momo": ("af_sky", 1.18, 1.0)}
# Hindi uses the free multi-language Kokoro v1.0 model (KIDS_KOKORO_MULTI_DIR, default models/kokoro-multi)
KOKORO_MULTI = Path(os.environ.get("KIDS_KOKORO_MULTI_DIR", ROOT / "models" / "kokoro-multi"))
CAST_HI = {"bolt": ("hm_omega", 1.10, 1.0), "momo": ("hf_beta", 1.12, 1.0)}
_tts = None
_tts_hi = None

def has_voice():
    return ((KOKORO_MULTI if LANG == "hi" else KOKORO) / "voices.bin").exists()

def hindi_tts():
    global _tts_hi
    if _tts_hi is None:
        import sherpa_onnx
        names = {"hf_alpha": 31, "hf_beta": 32, "hm_omega": 33, "hm_psi": 34}  # speaker ids in kokoro v1.0
        _tts_hi = (sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=str(KOKORO_MULTI / "model.onnx"), voices=str(KOKORO_MULTI / "voices.bin"),
                    tokens=str(KOKORO_MULTI / "tokens.txt"), data_dir=str(KOKORO_MULTI / "espeak-ng-data"),
                    lexicon=str(KOKORO_MULTI / "lexicon-us-en.txt"), lang="hi"),
                num_threads=os.cpu_count() or 2))), names)
    return _tts_hi

def spoken(text):
    text = re.sub(r"\bAI\b", "A.I.", text)
    return text.replace("&", "and")

def speak(who, text, tmp):
    """Mono float32 audio at SR for one line, or None without the voice model."""
    global _tts
    if not has_voice():
        return None
    if LANG == "hi":
        tts, names = hindi_tts()
        voice, pitch, speed = CAST_HI.get(who, CAST_HI["bolt"])
        a = tts.generate(text, sid=names[voice], speed=speed)
        return _pitch(a, pitch, tmp)
    if _tts is None:
        import sherpa_onnx
        model = next(p for p in ("model.int8.onnx", "model.onnx") if (KOKORO / p).exists())
        _tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=str(KOKORO / model), voices=str(KOKORO / "voices.bin"),
                    tokens=str(KOKORO / "tokens.txt"), data_dir=str(KOKORO / "espeak-ng-data")),
                num_threads=os.cpu_count() or 2)))
    voice, pitch, speed = CAST.get(who, CAST["bolt"])
    a = _tts.generate(spoken(text), sid=KOKORO_VOICES.index(voice), speed=speed)
    return _pitch(a, pitch, tmp)

def _pitch(a, pitch, tmp):
    raw = os.path.join(tmp, "_line_in.wav")
    out = os.path.join(tmp, "_line_out.raw")
    write_wav(raw, np.asarray(a.samples, dtype=np.float32), a.sample_rate)
    # raise the pitch without changing the speed, so the characters sound like cartoons
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
                    f"asetrate={a.sample_rate}*{pitch},aresample={SR},atempo={1 / pitch:.5f}",
                    "-f", "f32le", "-ac", "1", "-ar", str(SR), out], check=True)
    audio = np.fromfile(out, dtype=np.float32)
    os.remove(raw); os.remove(out)
    peak = np.abs(audio).max() or 1
    return audio * (0.8 / peak)

def write_wav(path, samples, rate):
    data = (np.clip(samples, -1, 1) * 32000).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(data.tobytes())

# ---------------------------------------------------------------- scenes
SCENES = {
    # sky top, sky bottom, ground, ground dark, dark (light text)
    "park": ((110, 200, 255), (255, 240, 215), (110, 196, 110), (86, 170, 96), False),
    "farm": ((130, 205, 255), (255, 232, 200), (140, 200, 90), (110, 172, 70), False),
    "space": ((12, 12, 44), (64, 34, 110), (150, 150, 170), (115, 115, 140), True),
    "ocean": ((70, 200, 235), (12, 70, 140), (240, 214, 150), (214, 186, 120), True),
    "night": ((18, 26, 74), (78, 64, 150), (46, 96, 90), (34, 74, 72), True),
}

def gradient(top, bot):
    y = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(top)[None, None, :] * (1 - y) + np.array(bot)[None, None, :] * y
    return Image.fromarray(np.repeat(arr, W, axis=1).astype(np.uint8)).convert("RGBA")

def scene_base(name, seed):
    top, bot, ground, ground_d, dark = SCENES.get(name, SCENES["park"])
    im = gradient(top, bot).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")  # on an RGB image, see-through fills blend properly
    rng = np.random.default_rng(seed)
    if name in ("park", "farm", "night"):
        far = tuple(min(255, c + 40) for c in ground_d) if not dark else tuple(c + 14 for c in ground_d)
        d.ellipse([-500, 1480, 640, 2200], fill=far)
        d.ellipse([420, 1450, 1600, 2200], fill=far)
        for x in rng.uniform(40, 1040, 6):  # trees on the far hills
            y = 1540 + rng.uniform(-30, 40)
            d.rectangle([x - 9, y, x + 9, y + 70], fill=(120, 84, 50))
            d.ellipse([x - 55, y - 80, x + 55, y + 25], fill=tuple(max(0, c - 25) for c in ground_d))
        d.ellipse([-300, 1640, 760, 2300], fill=ground)
        d.ellipse([360, 1680, 1420, 2300], fill=ground_d)
        d.rectangle([0, 1820, W, H], fill=ground_d)
        if name == "farm":
            bx, by = 830, 1500
            d.rectangle([bx, by, bx + 190, by + 150], fill=(200, 50, 50))
            d.polygon([(bx - 15, by), (bx + 95, by - 80), (bx + 205, by)], fill=(150, 40, 40))
            d.rectangle([bx + 70, by + 70, bx + 120, by + 150], fill=(255, 240, 220))
            for x in range(0, W, 70):
                d.rectangle([x, 1700, x + 14, 1790], fill=(240, 225, 200))
            d.rectangle([0, 1720, W, 1736], fill=(240, 225, 200)); d.rectangle([0, 1760, W, 1776], fill=(240, 225, 200))
        if not dark:
            for _ in range(26):  # flowers
                x, y = rng.uniform(0, W), rng.uniform(1830, H - 20)
                c = [(255, 110, 140), (255, 220, 60), (255, 255, 255), (190, 120, 255)][int(rng.integers(4))]
                d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=c)
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 200, 40))
    elif name == "space":
        for _ in range(140):
            x, y, r = rng.uniform(0, W), rng.uniform(0, 1700), rng.uniform(1, 3)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(rng.uniform(90, 230))))
        d.ellipse([-120, 1150, 160, 1430], fill=(255, 140, 90))  # planet peeking from the side
        d.arc([-220, 1240, 260, 1340], 160, 380, fill=(255, 220, 160), width=12)
        d.ellipse([-200, 1700, 1280, 2500], fill=ground)
        for _ in range(9):
            x, y, r = rng.uniform(60, 1020), rng.uniform(1780, 1880), rng.uniform(18, 40)
            d.ellipse([x - r, y - r * 0.45, x + r, y + r * 0.45], fill=ground_d)
    elif name == "ocean":
        for i in range(5):  # light rays
            x = 120 + i * 220
            d.polygon([(x, 0), (x + 90, 0), (x + 260, 1500), (x + 120, 1500)], fill=(255, 255, 255, 18))
        d.ellipse([-300, 1740, 1380, 2400], fill=ground)
        for _ in range(8):
            x, y = rng.uniform(40, 1040), rng.uniform(1800, 1900)
            d.ellipse([x - 22, y - 14, x + 22, y + 14], fill=(255, 170, 180))
    im = im.convert("RGBA")
    if dark:  # soft vignette makes the bright panels pop
        im = Image.alpha_composite(im, vignette())
    return im

_vig = None
def vignette():
    global _vig
    if _vig is None:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)
        a = (np.clip(r - 0.55, 0, 1) * 160).astype(np.uint8)
        arr = np.zeros((H, W, 4), np.uint8); arr[..., 3] = a
        _vig = Image.fromarray(arr, "RGBA")
    return _vig

class Layer:
    """See-through drawing: draw on a clear layer, then lay it over the frame."""
    def __init__(self, frame):
        self.frame, self.im = frame, Image.new("RGBA", frame.size, (0, 0, 0, 0))
    def __enter__(self):
        return ImageDraw.Draw(self.im)
    def __exit__(self, *a):
        self.frame.alpha_composite(self.im)

def scene_motion(frame, name, t, seed):
    """Moving parts drawn every frame: drifting clouds, a turning sun, twinkles, bubbles."""
    with Layer(frame) as d:
        _scene_motion(d, name, t, seed)

def _scene_motion(d, name, t, seed):
    rng = np.random.default_rng(seed)
    if name in ("park", "farm"):
        cx, cy = 985, 120
        for k in range(12):
            a = t * 0.4 + k * math.pi / 6
            d.line([(cx + math.cos(a) * 82, cy + math.sin(a) * 82), (cx + math.cos(a) * 120, cy + math.sin(a) * 120)],
                   fill=(255, 210, 60), width=10)
        d.ellipse([cx - 66, cy - 66, cx + 66, cy + 66], fill=(255, 214, 60), outline=(255, 180, 40), width=6)
        for i, (y, sp, sc) in enumerate(((430, 22, 1.0), (1340, 14, 0.8), (1060, 30, 0.6))):
            x = (rng.uniform(0, W) + t * sp) % (W + 400) - 200
            for dx, dy, r in ((0, 0, 50), (55, -20, 62), (118, 0, 46)):
                r *= sc
                d.ellipse([x + dx * sc - r, y + dy * sc - r, x + dx * sc + r, y + dy * sc + r], fill=(255, 255, 255, 200))
    elif name in ("space", "night"):
        if name == "night":
            d.ellipse([890, 70, 1030, 210], fill=(255, 246, 200))
            d.ellipse([930, 60, 1060, 190], fill=SCENES["night"][0])
        for k in range(18):
            x, y = rng.uniform(20, W - 20), rng.uniform(20, 1600)
            tw = (math.sin(t * rng.uniform(2, 4) + k) + 1) / 2
            r = 4 + tw * 7
            col = (255, 250, 200, int(120 + tw * 135))
            d.polygon([(x, y - r * 2), (x + r * 0.5, y - r * 0.5), (x + r * 2, y), (x + r * 0.5, y + r * 0.5),
                       (x, y + r * 2), (x - r * 0.5, y + r * 0.5), (x - r * 2, y), (x - r * 0.5, y - r * 0.5)], fill=col)
        if name == "night":
            for k in range(10):  # fireflies
                x = rng.uniform(0, W) + math.sin(t * 1.3 + k) * 40
                y = rng.uniform(1450, 1800) + math.cos(t * 1.1 + k * 2) * 30
                a = int((math.sin(t * 3 + k) + 1) * 110)
                d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 140, a))
    elif name == "ocean":
        for k in range(16):
            x = rng.uniform(20, W - 20) + math.sin(t * 2 + k) * 12
            sp = rng.uniform(60, 140)
            y = H - ((rng.uniform(0, H) + t * sp) % (H + 100))
            r = rng.uniform(8, 22)
            d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 170), width=4)
        for k in range(7):  # swaying seaweed
            bx = 40 + k * 165
            pts = [(bx + math.sin(t * 1.6 + k + j * 0.5) * j * 4, 1900 - j * 34) for j in range(9)]
            d.line(pts, fill=(40, 160, 90), width=22, joint="curve")

def sparkles(frame, t, seed):
    """A short burst of stars around the panel when something new appears."""
    if t > 0.7:
        return
    with Layer(frame) as d:
        _sparkles(d, t, seed)

def _sparkles(d, t, seed):
    rng = np.random.default_rng(seed)
    k = t / 0.7
    for i in range(12):
        a = rng.uniform(0, 2 * math.pi)
        dist = 120 + k * rng.uniform(260, 420)
        x, y = 540 + math.cos(a) * dist * 1.1, 735 + math.sin(a) * dist * 0.75
        r = (1 - k) * rng.uniform(10, 20)
        col = [(255, 214, 60), (255, 120, 160), (120, 230, 255)][i % 3] + (int(255 * (1 - k)),)
        d.polygon([(x, y - r * 2), (x + r * 0.5, y - r * 0.5), (x + r * 2, y), (x + r * 0.5, y + r * 0.5),
                   (x, y + r * 2), (x - r * 0.5, y + r * 0.5), (x - r * 2, y), (x - r * 0.5, y - r * 0.5)], fill=col)

def countdown(frame, n, t):
    """Ring timer in the panel corner: n seconds, t seconds since it started."""
    if t < 0 or t > n:
        return
    d = ImageDraw.Draw(frame)
    cx, cy, r = 900, 560, 72
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ORANGE)
    d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * (1 - t / n), fill=(255, 255, 255), width=14)
    num = str(max(1, n - int(t)))
    pop = 1 + 0.25 * max(0, 1 - (t % 1) * 4)
    f = font(int(80 * pop))
    w = f.getlength(num)
    d.text((cx - w / 2, cy - 52 * pop), num, font=f, fill=(255, 255, 255))

# ---------------------------------------------------------------- bubble with word-by-word captions
def draw_bubble(frame, who, text, progress):
    """progress: 0..1 share of the line already spoken; the word being spoken is highlighted."""
    d = ImageDraw.Draw(frame)
    f = font(66)
    box = (70, 1040, 1010, 1290)
    edge = BOLT_C if who == "bolt" else MOMO_C
    with Layer(frame) as sd:
        rounded(sd, (box[0] + 8, box[1] + 12, box[2] + 8, box[3] + 12), 46, fill=(0, 0, 0, 50))
    rounded(d, box, 46, fill=(255, 255, 255), outline=edge, width=8)
    tx = 260 if who == "bolt" else 820
    tip = tx + (-30 if who == "bolt" else 30)
    d.polygon([(tx - 40, box[3] - 4), (tx + 40, box[3] - 4), (tip, box[3] + 70)], fill=(255, 255, 255))
    d.line([(tx - 40, box[3]), (tip, box[3] + 70), (tx + 40, box[3])], fill=edge, width=8)
    name = "BOLT" if who == "bolt" else "MOMO"
    nf = font(40)
    nw = nf.getlength(name) + 50
    nx = box[0] + 40 if who == "bolt" else box[2] - 40 - nw
    rounded(d, (nx, box[1] - 30, nx + nw, box[1] + 30), 30, fill=edge)
    d.text((nx + 25, box[1] - 25), name, font=nf, fill=(255, 255, 255))
    lines = wrap(text, f, box[2] - box[0] - 90)
    if len(lines) > 2:  # long lines get a smaller font so they stay inside the bubble
        f = font(54)
        lines = wrap(text, f, box[2] - box[0] - 70)
    words = text.split()
    weights = np.cumsum([len(w) + 1 for w in words]) / sum(len(w) + 1 for w in words)
    current = int(np.searchsorted(weights, progress)) if progress < 1 else len(words)
    lh = 78 if f.size > 60 else 64
    y0 = (box[1] + box[3]) / 2 - lh * len(lines) / 2 + 4
    wi = 0
    for i, line in enumerate(lines):
        x = (box[0] + box[2]) / 2 - f.getlength(line) / 2
        for w_ in line.split():
            col = NAVY if wi < current else ((235, 120, 0) if wi == current else (178, 186, 204))
            d.text((x, y0 + i * lh), w_, font=f, fill=col)
            x += f.getlength(w_ + " ")
            wi += 1

def header(frame, ep, t, dark):
    d = ImageDraw.Draw(frame)
    ink = (255, 255, 255) if dark else NAVY
    shade = (8, 10, 40) if dark else (255, 255, 255)
    d.ellipse([46, 56, 166, 176], fill=(255, 255, 255), outline=ORANGE, width=6)
    head = sprite("bolt", "open", "smile").crop((10, 0, 410, 340))
    head = head.resize((96, int(96 * head.height / head.width)), Image.LANCZOS)
    frame.alpha_composite(head, (58, 76))
    d.text((186, 70), CHANNEL, font=font(46), fill=ink)
    d.text((186, 124), ep.get("series", "Fun Learning"), font=font(38), fill=ORANGE if dark else (226, 104, 0))
    title_f = font(84)
    pop = ease_out_back(t / 0.5)
    lines = wrap(ep["title"], title_f, 960)
    for i, line in enumerate(lines[:2]):
        if pop < 0.05:
            break
        tf = font(max(10, int(84 * pop)))
        lw = tf.getlength(line)
        y = 250 + i * 96 + (1 - pop) * 40
        d.text((W / 2 - lw / 2 + 5, y + 5), line, font=tf, fill=shade)
        d.text((W / 2 - lw / 2, y), line, font=tf, fill=ink)

def punch(frame, z):
    if z <= 1.001:
        return frame
    cw, ch = int(W / z), int(H / z)
    x0, y0 = (W - cw) // 2, (H - ch) // 2
    return frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)

def shadow_sprite(who):
    key = ("shadow", who)
    if key not in SPRITES:
        sh = Image.new("RGBA", (420, 80), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([60, 10, 360, 70], fill=(0, 0, 0, 70))
        SPRITES[key] = sh.filter(ImageFilter.GaussianBlur(8))
    return SPRITES[key]

# ---------------------------------------------------------------- render
def plan(ep, tmp):
    """Work out each beat's timing and voice audio."""
    timeline, t0 = [], 0.4
    for b in ep["beats"]:
        voice = speak(b["who"], b.get("voice", b["say"]), tmp) if b["who"] in ("bolt", "momo") else None
        talk = (len(voice) / SR) if voice is not None else b.get("dur", 3.6) * 0.55
        cd = b.get("prop", {}).get("countdown", 0)
        dur = max(b.get("dur", 0) if voice is None else 0, 0.15 + talk + 0.55 + cd)
        if voice is None:
            dur = max(dur, b.get("dur", 3.6))
        timeline.append({"start": t0, "dur": dur, "talk": talk, "voice": voice, "beat": b, "cd": cd})
        t0 += dur
    return timeline, t0

def render(ep, out_dir):
    global LANG
    LANG = ep.get("lang", "en")
    tmp = out_dir
    timeline, t_end = plan(ep, tmp)
    end_card = 3.0
    total = t_end + end_card
    scene = ep.get("scene", "park")
    dark = SCENES.get(scene, SCENES["park"])[4]
    seed = ep.get("seed", 1)
    base = scene_base(scene, seed)
    # mouth movement follows the loudness of the voice
    env = {}
    for seg in timeline:
        if seg["voice"] is not None:
            v = seg["voice"]
            hop = SR // FPS
            env[id(seg)] = [float(np.sqrt(np.mean(v[i:i + hop] ** 2))) for i in range(0, len(v), hop)]
    audio = make_audio(total, timeline, seed)
    wav = os.path.join(out_dir, f"_{ep['id']}.wav")
    write_wav(wav, audio, SR)
    out = os.path.join(out_dir, f"{ep['id']}.mp4")
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                           "-preset", "medium", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    for fi in range(int(total * FPS)):
        t = fi / FPS
        frame = base.copy()
        scene_motion(frame, scene, t, seed)
        header(frame, ep, t, dark)
        cur = None
        for seg in timeline:
            if seg["start"] <= t:
                cur = seg
        speaker, mouth_open, zoom = None, False, 1.0
        if cur and t < t_end:
            lt = t - cur["start"]
            b = cur["beat"]
            prop = b.get("prop", {"items": ep.get("icon", ["⭐"])})
            draw_prop(frame, prop, lt / 1.2)
            sparkles(frame, lt, seed + int(cur["start"] * 10))
            if cur["cd"]:
                countdown(frame, cur["cd"], lt - 0.15 - cur["talk"] - 0.2)
            speaker = b["who"]
            talk_t = lt - 0.15
            draw_bubble(frame, speaker, b["say"], min(1, max(0, talk_t / max(0.1, cur["talk"]))))
            if 0 <= talk_t < cur["talk"]:
                e = env.get(id(cur))
                if e:
                    k = min(len(e) - 1, int(talk_t * FPS))
                    mouth_open = e[k] > 0.045
                else:
                    mouth_open = int(t * 8) % 2 == 0
            zoom = 1 + 0.03 * math.exp(-lt * 5)
        elif t >= t_end:
            et = (t - t_end) / end_card
            draw_prop(frame, {"items": ["@bolt", "@momo"], "labels": TEXT[LANG]["names"]}, et * 2)
            sparkles(frame, t - t_end, seed + 99)
            d = ImageDraw.Draw(frame)
            panel = (70, 1040, 1010, 1290)
            rounded(d, panel, 46, fill=ORANGE)
            f = font(70)
            for i, line in enumerate([ep.get("end") or TEXT[LANG]["end"], TEXT[LANG]["more"].format(CHANNEL)]):
                lf = f if f.getlength(line) < 900 else font(56)
                lw = lf.getlength(line)
                d.text((W / 2 - lw / 2, 1080 + i * 86), line, font=lf, fill=(255, 255, 255))
        for who, x in (("bolt", 50), ("momo", 610)):
            phase = 0 if who == "bolt" else 1.7
            talking = speaker == who and cur is not None and 0 <= t - cur["start"] - 0.15 < cur["talk"]
            bob = math.sin(t * (6 if talking else 2.2) + phase) * (14 if talking else 8)
            blink = (t + phase) % 3.4 < 0.13
            mouth = ("open" if mouth_open else "closed") if talking else ("smile" if who == "bolt" else "closed")
            sp = sprite(who, "closed" if blink else "open", mouth)
            scale = 0.95 if talking else 0.88
            spr = sp.resize((int(sp.width * scale), int(sp.height * scale)), Image.BILINEAR)
            frame.alpha_composite(shadow_sprite(who), (x + int((sp.width * 0.9 - 420) / 2), 1818))
            frame.alpha_composite(spr, (x + int(sp.width * (0.9 - scale) / 2), int(1395 + (0.9 - scale) * 500 + bob)))
        d = ImageDraw.Draw(frame)
        wm = CHANNEL.lower()
        d.text((W - 60 - font(34, False).getlength(wm), H - 70), wm, font=font(34, False), fill=(255, 255, 255))
        frame = punch(frame, zoom)
        ff.stdin.write(frame.convert("RGB").tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {ep['id']}")
    os.remove(wav)
    print("wrote", out, f"{total:.1f}s", "with voices" if has_voice() else "with talk blips")
    return out

# ---------------------------------------------------------------- audio
def add(mix, s, clip):
    s = int(s)
    if s >= len(mix):
        return
    mix[s:s + len(clip)] += clip[: len(mix) - s]

def make_audio(total, timeline, seed):
    n = int(SR * (total + 0.5))
    music = np.zeros(n)
    # cheerful I-V-vi-IV in C, plucky arpeggio + bass
    chords = [[261.6, 329.6, 392.0], [196.0, 246.9, 392.0], [220.0, 261.6, 329.6], [174.6, 220.0, 349.2]]
    beat = 60 / 112
    i, tpos = 0, 0.0
    while tpos < total:
        ch = chords[(i // 8) % 4]
        s = tpos * SR
        add(music, s, tone(ch[[0, 1, 2, 1][i % 4]] * 2, beat * 0.9, "tri", 0.07))
        if i % 4 == 0:
            add(music, s, tone(ch[0] / 2, beat * 1.8, "sine", 0.14))
        if i % 2 == 1:
            m = int(SR * 0.03)
            add(music, s, np.random.default_rng(i).normal(0, 1, m) * np.exp(-np.arange(m) / 200) * 0.025)
        i += 1
        tpos = i * beat / 2
    voice = np.zeros(n)
    fx = np.zeros(n)
    duck = np.ones(n)
    rng = np.random.default_rng(seed)
    for seg in timeline:
        st = seg["start"]
        b = seg["beat"]
        prop = b.get("prop", {})
        for k in range(len(prop.get("items", []))):  # a pop as each picture appears
            add(fx, (st + 0.14 * k) * SR, tone(660 + 120 * k, 0.09, "sine", 0.12))
        for k, mk in enumerate(prop.get("marks", [])):
            if mk:
                at = st + (1.2 + 0.35 * k) * 0.4
                add(fx, at * SR, tone(1320, 0.25, "sine", 0.1)); add(fx, (at + 0.08) * SR, tone(1760, 0.3, "sine", 0.08))
        if seg["voice"] is not None:
            s = int((st + 0.15) * SR)
            add(voice, s, seg["voice"])
            duck[s:s + len(seg["voice"])] = 0.45
        elif b["who"] in ("bolt", "momo"):
            words = len(b["say"].split())
            for k in range(words):
                f = (880 if b["who"] == "bolt" else 520) * rng.uniform(0.85, 1.25)
                add(voice, (st + 0.15 + seg["talk"] * k / max(1, words)) * SR,
                    tone(f, 0.07, "square" if b["who"] == "bolt" else "sine", 0.08))
        if seg["cd"]:
            c0 = st + 0.15 + seg["talk"] + 0.2
            for k in range(seg["cd"]):
                add(fx, (c0 + k) * SR, tone(1000, 0.05, "square", 0.05))
    duck = np.convolve(duck, np.ones(2205) / 2205, mode="same")  # smooth the ducking
    mix = music * (0.75 if has_voice() else 1.0) * duck + voice + fx
    fade = int(SR * 1.0)
    mix[-fade:] *= np.linspace(1, 0, fade)
    return np.clip(mix, -1, 1)

if __name__ == "__main__":
    eps = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    want = set(sys.argv[3:])
    for ep in eps:
        if not want or ep["id"] in want:
            render(ep, out)
