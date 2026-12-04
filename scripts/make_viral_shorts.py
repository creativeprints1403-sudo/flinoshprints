"""Render text-only viral-style Shorts for the Hours Saved by Ai channel.

Each Short: a 2-second punch hook, the problem, the exact prompt typed out,
the result, and a follow call. 1080x1920, 30 fps, with a synth beat.
Usage: python3 scripts/make_viral_shorts.py [slug ...]
"""
import math, subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
NAVY, AMBER, WHITE, BOX = (19, 34, 64), (255, 170, 20), (255, 255, 255), (10, 18, 36)
GREEN = (60, 210, 120)
F = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
OUT = Path("assets/youtube")

SHORTS = [
    ("inbox-30-seconds", "STOP|reading every email.", "50 unread emails. No time.",
     "Summarise these emails. List only what I must do, who it's for, and the deadline.",
     "A 5-line to-do list instead of 50 emails."),
    ("meeting-notes", "YOUR|meeting notes are useless.", "Pages of notes. Zero next steps.",
     "Turn these notes into action items: owner, task, due date. Table format.",
     "Clear action table, ready to share."),
    ("polite-no", "SAY|no without guilt.", "Someone wants a favour you can't do.",
     "Write a warm, short email saying no to this request and offer one alternative.",
     "Kind, firm reply in 10 seconds."),
    ("excel-messy-names", "FIX|messy names in 1 formula.", "  rAHUL   sharma  ...in 500 rows.",
     "Give me an Excel formula to trim spaces and fix capitals in A2.",
     "=PROPER(TRIM(A2))  then drag down."),
    ("long-pdf", "DON'T|read the whole PDF.", "40 pages. You need 5 facts.",
     "Summarise this document in 5 bullet points. Then list any numbers or dates.",
     "The 5 points that matter, in seconds."),
    ("plan-your-week", "PLAN|your whole week in 1 prompt.", "Too many tasks. No plan.",
     "Here are my tasks and deadlines. Build a Mon-Fri plan, hardest work in the mornings.",
     "A week plan you can follow today."),
    ("ask-me-questions", "THIS|one line fixes bad AI answers.", "Generic answers? Add this to any prompt:",
     "Before you answer, ask me 3 questions to understand what I need.",
     "Answers that fit you, not everyone."),
    ("reply-templates", "NEVER|type the same reply twice.", "Same customer questions, every day.",
     "Write 5 short reply templates for my most common customer questions: price, delivery, refunds.",
     "Copy, paste, send. Done."),
    ("excel-split-names", "SPLIT|full names instantly.", "First and last name stuck in one cell?",
     "Excel formula to split the full name in A2 into first and last name.",
     "=TEXTSPLIT(A2, \" \")  in Excel 365."),
]

TIP = {"label": "Try this:"}
ADCUT = {"label": "How it works:", "end": ["Your ad,", "ready in", "2 minutes."],
         "cta": "Packs from Rs 499: adcut.onrender.com"}

SHORTS += [
    ("money-50-30-20", "SPLIT|your salary like this.", "Salary gone by the 20th?",
     "50% needs. 30% wants. 20% savings. Move the 20% out on payday.",
     "Savings happen first, not last.", TIP),
    ("money-rule-of-72", "DOUBLE|your money: do this maths.", "When will your savings double?",
     "Divide 72 by the yearly interest rate. 72 / 8% = 9 years.",
     "The Rule of 72, in your head.", TIP),
    ("english-very-words", "STOP|saying 'very' in English.", "Sound smarter in one swap.",
     "Very good = excellent. Very tired = exhausted. Very big = huge. Very happy = thrilled.",
     "Fewer words, stronger English.", {"label": "Say this instead:"}),
    ("english-late-reply", "DON'T|say 'sorry for the late reply'.", "It makes you sound guilty.",
     "Say: 'Thank you for your patience.'",
     "Polite, confident, professional.", {"label": "Say this instead:"}),
    ("tech-clipboard-history", "YOUR|PC remembers everything you copy.", "Copied over something important?",
     "Press Windows + V. Turn on clipboard history once. Pick any item you copied.",
     "Never lose a copied line again.", {"label": "On Windows:"}),
    ("tech-reopen-tab", "CLOSED|a tab by mistake?", "Don't search for it again.",
     "Press Ctrl + Shift + T. Press again for the tab before that.",
     "Works in Chrome, Edge and Firefox.", {"label": "Press this:"}),
    ("productivity-2-minute-rule", "THIS|rule kills your to-do list.", "Small tasks pile up all day.",
     "If it takes less than 2 minutes, do it now. Reply, file, pay, delete.",
     "The 2-minute rule. Tiny tasks gone.", TIP),
    ("study-feynman", "LEARN|anything faster.", "Reading again and again doesn't stick.",
     "Explain the topic in simple words, like to a 12-year-old. Where you get stuck, re-learn that part.",
     "The Feynman technique.", TIP),
    ("phone-copy-text-photo", "COPY|text from any photo.", "Typing from a photo or a board?",
     "Open Google Lens, point at the text, tap Text, then Copy.",
     "Paste it anywhere. Zero typing.", {"label": "On your phone:"}),
    ("excel-today-date", "STOP|typing today's date.", "Typing dates in Excel all day?",
     "Press Ctrl + ; (semicolon) in any cell.",
     "Today's date, instantly.", {"label": "Press this:"}),
    # AdCut features and pricing (v2, Dec 2026): no free credits any more, so no free offer.
    ("adcut-how-it-works-v2", "PHOTOS|in. Video ad out.", "No time to make Reels for your shop?",
     "1. Add 2 to 8 product photos. 2. Tap AI write. 3. Pick a style. 4. Make video.",
     "A ready-to-post ad with captions, music and your logo.", ADCUT),
    ("adcut-styles-v2", "6|video styles. Same photos.", "Every shop Reel looks the same?",
     "Sale. Elegant. Bold. Festival. AI Motion. AI Splash.",
     "Pick the look that fits your shop.", dict(ADCUT, label="Pick a style:")),
    ("adcut-ai-motion-v2", "STILL|photos? Make them move.", "Flat product photos get scrolled past.",
     "Style: AI Motion. Your product photos come alive with real AI movement.",
     "A moving ad from photos you already have.", dict(ADCUT, label="Try this style:")),
    ("adcut-ai-splash-v2", "BIG|brand ads from phone photos.", "Want ads like the big brands make?",
     "Style: AI Splash. Your product floats in a swirl of its ingredients.",
     "A big-brand look for a small shop.", dict(ADCUT, label="Try this style:")),
    ("adcut-formats-v2", "ONE|ad for every screen.", "Reels, feed, YouTube and the TV in your shop?",
     "9:16 Reels, Shorts, Status. 1:1 feed. 4:5 portrait. 16:9 YouTube or shop TV.",
     "The right size for every place you post.", dict(ADCUT, label="Pick a size:")),
    ("adcut-pricing-v2", "VIDEO|ads from Rs 20 each.", "Editors charge thousands per video.",
     "10 credits Rs 499. 50 credits Rs 1,499. 200 credits Rs 3,999. Pay once, no subscription.",
     "Buy a pack once. Use it anytime.", dict(ADCUT, label="Pricing:")),
]

def font(name, size):
    return ImageFont.truetype(name if name.startswith("/") else F + name, size)

def wrap(draw, text, fnt, width):
    lines, line = [], ""
    for word in text.split(" "):
        test = (line + " " + word).strip()
        if draw.textlength(test, font=fnt) <= width or not line:
            line = test
        else:
            lines.append(line); line = word
    return lines + [line]

def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3

# scene timings (seconds)
HOOK, PROB, PROMPT, RESULT, CTA = 2.2, 2.6, 6.0, 3.2, 2.5
TOTAL = HOOK + PROB + PROMPT + RESULT + CTA

def frame(t, spec):
    _, hook, problem, prompt, result = spec[:5]
    opt = spec[5] if len(spec) > 5 else {}
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    # progress bar keeps people watching
    d.rectangle([0, 0, int(W * t / TOTAL), 14], fill=AMBER)
    d.text((60, H - 110), "HOURS SAVED BY AI", font=font("Inter-ExtraBold.otf", 34), fill=(150, 165, 195))
    x = 80
    if t < HOOK:
        first, rest = hook.split("|")
        s = 0.6 + 0.4 * ease(t / 0.35) + 0.04 * math.sin(t * 9) * (t > 0.35)
        big = font("InterDisplay-Black.otf", int(170 * s))
        lines = [first] + wrap(d, rest.upper(), font("InterDisplay-Black.otf", 150), W - 160)
        y = 560
        for i, ln in enumerate(lines):
            f = big if i == 0 else font("InterDisplay-Black.otf", 140)
            if i and t < 0.25 + i * 0.12:
                continue
            d.text((x, y), ln, font=f, fill=AMBER if i == 0 else WHITE)
            y += f.size + 20
        return img
    t -= HOOK
    if t < PROB:
        f = font("InterDisplay-ExtraBold.otf", 96)
        y = 700 + int(60 * (1 - ease(t / 0.4)))
        for ln in wrap(d, problem, f, W - 160):
            d.text((x, y), ln, font=f, fill=WHITE); y += 120
        return img
    t -= PROB
    if t < PROMPT:
        d.text((x, 520), opt.get("label", "Paste this into ChatGPT:"), font=font("InterDisplay-ExtraBold.otf", 72), fill=AMBER)
        mf = font(MONO, 54)
        shown = prompt[: int(len(prompt) * min(1, t / (PROMPT * 0.7)))]
        lines = wrap(d, prompt, mf, W - 240)
        d.rounded_rectangle([60, 640, W - 60, 640 + 80 + 72 * len(lines)], 28, fill=BOX)
        y, left = 680, len(shown)
        for ln in lines:
            part = ln[:max(0, left)]
            d.text((110, y), part, font=mf, fill=WHITE)
            left -= len(ln) + 1; y += 72
        if int(t * 3) % 2 == 0 and len(shown) < len(prompt):
            d.text((110 + d.textlength(part, font=mf), y - 72), "|", font=mf, fill=AMBER)
        return img
    t -= PROMPT
    if t < RESULT:
        a = ease(t / 0.4)
        d.text((x, 620), "Result:", font=font("InterDisplay-ExtraBold.otf", 80), fill=GREEN)
        mono = result.startswith("=")
        f = font(MONO, 76) if mono else font("InterDisplay-Black.otf", 104)
        y = 760 + int(50 * (1 - a))
        for ln in wrap(d, result, f, W - 160):
            d.text((x, y), ln, font=f, fill=AMBER if mono else WHITE); y += f.size + 26
        return img
    t -= RESULT
    f = font("InterDisplay-Black.otf", 120)
    s = 1 + 0.03 * math.sin(t * 6)
    y = 640
    for i, ln in enumerate(opt.get("end", ["That's", "hours", "saved."])):
        d.text((x, y), ln, font=font("InterDisplay-Black.otf", int(130 * s)), fill=AMBER if i == 1 else WHITE)
        y += 160
    sub = font("InterDisplay-ExtraBold.otf", 70)
    for ln in wrap(d, opt.get("cta", "Follow for one every day."), sub, W - 160):
        d.text((x, y + 60), ln, font=sub, fill=WHITE); y += 90
    return img

def beat(path, seconds):
    sr = 44100
    n = int(sr * seconds)
    t = np.arange(n) / sr
    out = np.zeros(n)
    bpm = 118
    step = 60 / bpm
    for k in range(int(seconds / step) + 1):
        s = int(k * step * sr)
        L = min(int(0.25 * sr), n - s)
        if L <= 0: break
        tt = np.arange(L) / sr
        kick = np.sin(2 * np.pi * (55 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 9)
        out[s:s + L] += 0.9 * kick
        if k % 2:  # off-beat hat
            h = min(int(0.05 * sr), n - s - int(step * sr / 2))
            if h > 0:
                hs = s + int(step * sr / 2)
                out[hs:hs + h] += 0.12 * np.random.randn(h) * np.exp(-np.arange(h) / sr * 80)
    chords = [(220, 277.2, 329.6), (196, 246.9, 293.7), (174.6, 220, 261.6), (196, 246.9, 293.7)]
    bar = step * 4
    for i, ch in enumerate(chords * 10):
        s, e = int(i * bar * sr), int((i + 1) * bar * sr)
        if s >= n: break
        e = min(e, n); tt = t[s:e] - t[s]
        env = np.minimum(1, tt * 4) * np.exp(-tt * 0.6)
        out[s:e] += 0.08 * env * sum(np.sin(2 * np.pi * f * tt) for f in ch)
    fade = np.minimum(1, (n - np.arange(n)) / (sr * 0.8))
    out = out * fade / max(1e-9, np.abs(out).max()) * 0.7
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())

def render(spec):
    slug = spec[0]
    OUT.mkdir(parents=True, exist_ok=True)
    wav = Path(f"/tmp/beat-{slug}.wav")
    beat(wav, TOTAL)
    dst = OUT / f"viral-{slug}.mp4"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                          "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(dst)],
                         stdin=subprocess.PIPE)
    for i in range(int(TOTAL * FPS)):
        p.stdin.write(frame(i / FPS, spec).tobytes())
    p.stdin.close(); p.wait()
    wav.unlink()
    print(dst)

if __name__ == "__main__":
    want = set(sys.argv[1:])
    for spec in SHORTS:
        if not want or spec[0] in want:
            render(spec)
