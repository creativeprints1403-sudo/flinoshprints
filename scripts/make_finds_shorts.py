"""Render "Under ₹999 Finds" Shorts from scripts/finds.json.

Each Short (about 25 s, 1080x1920, 30 fps): a hook, what the product is, three
reasons, one thing to check before buying, and a call to the finds page in the
channel bio. Free tools only: Pillow, ffmpeg and the Kokoro voice (sherpa-onnx).
Without the voice model it still renders, silent, with timed scenes.

Usage: python3 scripts/make_finds_shorts.py [id ...]   (default: all finds)
Output: assets/finds/find-<id>-<slug>.mp4
"""
import json, os, re, subprocess, sys, tempfile, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "finds"
W, H, FPS, SR = 1080, 1920, 30, 44100
KOKORO = Path(os.environ.get("FINDS_KOKORO_DIR", ROOT / "models" / "kokoro"))
VOICES = ["af", "af_bella", "af_nicole", "af_sarah", "af_sky", "am_adam",
          "am_michael", "bf_emma", "bf_isabella", "bm_george", "bm_lewis"]
VOICE, SPEED = os.environ.get("FINDS_VOICE", "af_bella"), 1.08
PAGE = "flinoshprints.com/finds"

INTER = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
BG_TOP, BG_BOT = (255, 196, 0), (255, 120, 40)
INK, WHITE, CARD, GREEN = (24, 20, 30), (255, 255, 255), (255, 251, 240), (20, 150, 80)


def font(weight, size):
    try:
        return ImageFont.truetype(INTER.format(weight), size)
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def emoji_img(ch, size):
    try:
        f = ImageFont.truetype(EMOJI, 109)
    except OSError:
        return None
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
    box = im.getbbox()
    if not box:
        return None
    im = im.crop(box)
    s = size / max(im.size)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def wrap(draw, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def background():
    g = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array(BG_TOP), np.array(BG_BOT)
    arr = (top * (1 - g) + bot * g).astype(np.uint8)
    return Image.fromarray(np.repeat(arr, W, axis=1), "RGB")


BG = None


def base(find):
    """Background with the 'Find #N' badge and the disclosure line."""
    global BG
    if BG is None:
        BG = background()
    im = BG.copy()
    d = ImageDraw.Draw(im)
    badge = f"FIND #{find['id']}"
    f = font("Black", 64)
    tw = d.textlength(badge, font=f)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 150, W / 2 + tw / 2 + 40, 260), 55, fill=INK)
    d.text((W / 2, 205), badge, font=f, fill=BG_TOP, anchor="mm")
    f = font("Medium", 32)
    d.text((W / 2, H - 150), "Paid links. As an Amazon Associate", font=f, fill=INK, anchor="mm")
    d.text((W / 2, H - 108), "we earn from qualifying purchases.", font=f, fill=INK, anchor="mm")
    return im


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def text_block(d, lines, f, y, fill, alpha_t, gap=1.18):
    lh = int(f.size * gap)
    for i, line in enumerate(lines):
        dy = int((1 - ease(alpha_t)) * 40)
        d.text((W / 2, y + i * lh + dy), line, font=f, fill=fill, anchor="mm")
    return y + len(lines) * lh


def scene_frame(find, kind, t, dur):
    """One frame of a scene at time t (seconds) of dur."""
    im = base(find)
    d = ImageDraw.Draw(im)
    pop = ease(t / 0.35)
    if kind == "hook":
        e = emoji_img(find["emoji"], int(380 * (0.6 + 0.4 * pop)))
        if e:
            im.paste(e, (int(W / 2 - e.width / 2), int(620 - e.height / 2)), e)
        f = font("Black", 96)
        text_block(d, wrap(d, find["hook"], f, 940), f, 1000, INK, t / 0.3)
    elif kind == "what":
        e = emoji_img(find["emoji"], 200)
        if e:
            im.paste(e, (int(W / 2 - e.width / 2), 330), e)
        f = font("Black", 84)
        y = text_block(d, wrap(d, find["name"], f, 960), f, 680, INK, t / 0.3)
        d.rounded_rectangle((90, y + 20, W - 90, y + 520), 40, fill=CARD)
        f2 = font("SemiBold", 58)
        text_block(d, wrap(d, find["what"], f2, 820), f2, y + 120, INK, (t - 0.2) / 0.3)
        pf = font("ExtraBold", 60)
        pw = d.textlength(find["price"], font=pf)
        d.rounded_rectangle((W / 2 - pw / 2 - 40, y + 580, W / 2 + pw / 2 + 40, y + 690), 55, fill=GREEN)
        d.text((W / 2, y + 635), find["price"], font=pf, fill=WHITE, anchor="mm")
    elif kind == "why":
        d.text((W / 2, 420), "WHY PEOPLE BUY IT", font=font("Black", 72), fill=INK, anchor="mm")
        step = dur / 3
        f = font("Bold", 60)
        y = 580
        for i, reason in enumerate(find["why"]):
            if t < i * step:
                break
            a = ease((t - i * step) / 0.3)
            lines = wrap(d, reason, f, 720)
            hgt = 70 * len(lines) + 90
            x0 = int(90 + (1 - a) * 200)
            d.rounded_rectangle((x0, y, x0 + 900, y + hgt), 36, fill=CARD)
            d.ellipse((x0 + 40, y + hgt / 2 - 40, x0 + 120, y + hgt / 2 + 40), fill=GREEN)
            d.text((x0 + 80, y + hgt / 2), "✓", font=font("Black", 56), fill=WHITE, anchor="mm")
            for j, line in enumerate(lines):
                d.text((x0 + 160, y + 45 + j * 70), line, font=f, fill=INK, anchor="lt")
            y += hgt + 40
    elif kind == "check":
        d.text((W / 2, 480), "BEFORE YOU BUY", font=font("Black", 80), fill=INK, anchor="mm")
        d.rounded_rectangle((90, 600, W - 90, 1300), 40, fill=INK)
        f = font("Bold", 64)
        lines = wrap(d, find["check"], f, 800)
        text_block(d, lines, f, 950 - (len(lines) - 1) * 38, BG_TOP, t / 0.3)
    else:  # cta
        f = font("Black", 92)
        y = text_block(d, ["Want the link?"], f, 560, INK, t / 0.3)
        d.rounded_rectangle((90, y + 40, W - 90, y + 560), 40, fill=CARD)
        text_block(d, ["Tap the link", "in our channel bio"], font("ExtraBold", 66), y + 150, INK, (t - 0.15) / 0.3)
        d.text((W / 2, y + 430), PAGE, font=font("Black", 56), fill=(200, 70, 0), anchor="mm")
        d.text((W / 2, y + 680), f"Look for Find #{find['id']}", font=font("Black", 76), fill=INK, anchor="mm")
        d.text((W / 2, y + 800), "Follow for a new find every day", font=font("Bold", 52), fill=INK, anchor="mm")
    return im


def scenes(find):
    """(kind, narration) for each scene."""
    return [
        ("hook", find["hook"]),
        ("what", f"{find['name']}. {find['what']} {find['price'].capitalize()}."),
        ("why", ". ".join(find["why"]) + "."),
        ("check", "Before you buy: " + find["check"]),
        ("cta", f"Want it? The link is on our finds page, in the channel bio. Look for find number {find['id']}."),
    ]


_tts = None


def speak(text):
    global _tts
    if not (KOKORO / "voices.bin").exists():
        return None
    if _tts is None:
        import sherpa_onnx
        model = next(p for p in ("model.int8.onnx", "model.onnx") if (KOKORO / p).exists())
        _tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=str(KOKORO / model), voices=str(KOKORO / "voices.bin"),
                    tokens=str(KOKORO / "tokens.txt"), data_dir=str(KOKORO / "espeak-ng-data")),
                num_threads=os.cpu_count() or 2)))
    text = text.replace("₹", "rupees ").replace("&", "and")
    text = re.sub(r"rupees (\d+)", r"\1 rupees", text)
    a = _tts.generate(text, sid=VOICES.index(VOICE), speed=SPEED)
    audio = np.asarray(a.samples, dtype=np.float32)
    if a.sample_rate != SR:
        idx = np.linspace(0, len(audio) - 1, int(len(audio) * SR / a.sample_rate))
        audio = np.interp(idx, np.arange(len(audio)), audio).astype(np.float32)
    peak = np.abs(audio).max() or 1
    return audio * (0.85 / peak)


def bed(n):
    """A soft, quiet two-chord pad under the voice."""
    t = np.arange(n) / SR
    out = np.zeros(n, dtype=np.float32)
    for i, chord in enumerate([(261.6, 329.6, 392.0), (220.0, 277.2, 329.6)]):
        mask = ((t // 2).astype(int) % 2) == i
        for fr in chord:
            out += mask * np.sin(2 * np.pi * fr * t) * 0.018
    beat = (np.mod(t, 0.5) < 0.03) * np.sin(2 * np.pi * 70 * t) * 0.08
    return out + beat.astype(np.float32)


def write_wav(path, samples):
    data = (np.clip(samples, -1, 1) * 32000).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())


def render(find):
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"find-{find['id']}-{find['slug']}.mp4"
    parts, timing = [], []
    for kind, line in scenes(find):
        a = speak(line)
        if a is None:
            a = np.zeros(int(SR * max(2.5, len(line.split()) / 2.6)), dtype=np.float32)
        a = np.concatenate([np.zeros(int(SR * 0.15), np.float32), a, np.zeros(int(SR * 0.35), np.float32)])
        parts.append(a); timing.append((kind, len(a) / SR))
    voice = np.concatenate(parts)
    audio = voice + bed(len(voice))
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        write_wav(wav, audio)
        total = int(round(len(voice) / SR * FPS))
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
               "-movflags", "+faststart", str(out)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        frame, start = 0, 0.0
        for kind, dur in timing:
            end = start + dur
            last, last_key = None, None
            while frame < total and frame / FPS < end:
                t = frame / FPS - start
                key = round(t, 2) if t < 0.6 or kind == "why" else "static"
                if key != last_key or last is None:
                    last, last_key = scene_frame(find, kind, t, dur).tobytes(), key
                p.stdin.write(last)
                frame += 1
            start = end
        while frame < total:
            p.stdin.write(last); frame += 1
        p.stdin.close()
        if p.wait():
            sys.exit(f"ffmpeg failed for find {find['id']}")
    return out


def load():
    return json.loads((ROOT / "scripts" / "finds.json").read_text())["finds"]


if __name__ == "__main__":
    want = {int(a) for a in sys.argv[1:]}
    for f in load():
        if not want or f["id"] in want:
            print(render(f))
