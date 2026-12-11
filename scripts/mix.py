"""Builds the soundtrack of one concept: ElevenLabs layers plus locally synthesised ticks and bells."""
import sys, subprocess, numpy as np, os, wave
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# FFMPEG overrides the static binary that the imageio-ffmpeg package supplies.
FF = os.environ.get("FFMPEG")
if not FF:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
SFX = os.path.join(ROOT, "sound_effects")
SR = 48000

def load(name):
    raw = subprocess.run([FF, "-v", "quiet", "-i", os.path.join(SFX, name), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True).stdout
    d = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    return d / max(1e-6, np.abs(d).max())

def place(buf, clip, t, gain=1.0, fade_out=None):
    i = int(t * SR)
    if i < 0: clip = clip[-i:]; i = 0
    n = min(len(clip), len(buf) - i)
    if n <= 0: return
    c = clip[:n] * gain
    if fade_out:
        k = min(n, int(fade_out * SR)); c[-k:] *= np.linspace(1, 0, k)[:, None]
    buf[i:i+n] += c

def bell(freq, dur=3.0, decay=1.6, gain=1.0, pan=0.0):
    t = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(t)
    for ratio, amp, dk in ((1, 1.0, 1.0), (2.0, 0.35, 1.6), (2.76, 0.25, 2.4), (5.4, 0.1, 4.0)):
        s += amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t * decay * dk)
    s *= np.minimum(1, t / 0.004) * gain
    return np.stack([s * (1 - pan) , s * (1 + pan)], axis=1) * 0.5

def ticks(t0, t1, count, seed, gain=0.25):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(count):
        n = int(0.012 * SR)
        noise = rng.standard_normal(n)
        noise = np.diff(noise, prepend=0)              # brighter, glassy
        env = np.exp(-np.arange(n) / (0.0018 * SR))
        f = rng.uniform(2500, 5200); tt = np.arange(n) / SR
        c = (0.5 * noise + np.sin(2 * np.pi * f * tt)) * env * rng.uniform(0.4, 1.0) * gain
        pan = rng.uniform(-0.7, 0.7)
        out.append((rng.uniform(t0, t1), np.stack([c * (1 - pan), c * (1 + pan)], axis=1) * 0.5))
    return out

def sub(t_len=2.5, freq=48, gain=0.5):
    t = np.arange(int(t_len * SR)) / SR
    s = np.sin(2 * np.pi * freq * t) * np.exp(-t * 2.2) * np.minimum(1, t / 0.02) * gain
    return np.stack([s, s], axis=1)

def onset(clip, t0=0.0, t1=None, window=0.01):
    """Time in seconds of the strongest rise of loudness between t0 and t1: the attack of a hit."""
    mono = np.abs(clip).mean(axis=1)
    w = max(1, int(window * SR))
    env = np.convolve(mono, np.ones(w) / w, mode="same")
    rise = np.diff(env, prepend=env[0])
    i0 = int(t0 * SR); i1 = len(rise) if t1 is None else min(len(rise), int(t1 * SR))
    return (i0 + int(np.argmax(rise[i0:i1]))) / SR

def peak(clip, window=0.05):
    """Time in seconds of the loudest moment: the climax of a crescendo."""
    mono = np.abs(clip).mean(axis=1)
    w = max(1, int(window * SR))
    return int(np.argmax(np.convolve(mono, np.ones(w) / w, mode="same"))) / SR

def place_hit(buf, clip, t, gain=1.0, search=(0.0, None), fade_out=None):
    """Places a clip so that its strongest attack lands at time t."""
    place(buf, clip, t - onset(clip, *search), gain, fade_out)

def duck(buf, t0, t1, depth, ramp=0.08):
    """Lowers the level between t0 and t1, with short ramps."""
    n = len(buf); env = np.ones(n, np.float32)
    a, b, r = int(t0 * SR), int(t1 * SR), int(ramp * SR)
    env[a:b] = depth
    env[max(0, a - r):a] = np.linspace(1, depth, a - max(0, a - r))
    env[b:min(n, b + r)] = np.linspace(depth, 1, min(n, b + r) - b)
    buf *= env[:, None]

def write(buf, path):
    peak = np.abs(buf).max(); buf = buf / peak * 0.89
    pcm = (np.clip(buf, -1, 1) * 32767).astype(np.int16)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

def concept(name):
    swell, hit, wh2, wh3 = load("swell3.mp3"), load("hit4.mp3"), load("whoosh2.mp3"), load("whoosh3.mp3")
    if name == "A":
        buf = np.zeros((int(6.0 * SR), 2), np.float32)
        for t, c in ticks(0.05, 1.0, 46, 1, 0.16): place(buf, c, t)          # tile ripple
        place(buf, swell, 0.75, 0.55)                                          # jellyfish rises
        for t, c in ticks(3.3, 3.95, 60, 2, 0.28): place(buf, c, t)           # mosaic lights up
        place(buf, hit, 3.72, 0.9); place(buf, sub(), 3.86, 0.6)               # monogram appears
        place(buf, wh2, 3.95, 0.55)                                            # second A turns
        place(buf, bell(659.25, gain=0.35), 4.6); place(buf, bell(987.77, gain=0.18, pan=0.3), 4.66)
    elif name == "B":
        buf = np.zeros((int(7.0 * SR), 2), np.float32)
        place(buf, swell, -0.3, 0.6); place(buf, load("swell4.mp3"), 1.6, 0.45)
        place(buf, hit, 3.92, 0.85); place(buf, sub(3.0, 44), 4.05, 0.55)       # title appears
        place(buf, bell(554.37, 4, 1.1, 0.25, -0.3), 4.1); place(buf, bell(830.61, 4, 1.2, 0.16, 0.3), 4.2)
        for t, c in ticks(4.1, 5.2, 18, 3, 0.07): place(buf, c, t)            # sparkle
    elif name == "G":
        # Impact at frame 156 (5.17 s). See brief/cues_g.md.
        impact = 155 / 30
        buf = np.zeros((int(8.5 * SR), 2), np.float32)
        music = np.zeros_like(buf)
        # The music take is a crescendo: its climax, not an attack, lands on the impact.
        g_music = load("g_music.mp3")
        place(music, g_music, impact - peak(g_music), 1.0)
        duck(music, 4.70, impact - 0.03, 0.25)                                   # held breath before the fall
        buf += music
        place(buf, load("g_fire.mp3"), 0.08, 0.35, fade_out=1.2)                 # the hearth catches fire
        place(buf, load("g_fall.mp3"), impact - 0.75, 0.6, fade_out=0.1)        # the turned A falls
        place_hit(buf, load("g_stone.mp3"), impact, 0.85)                        # stone impact and debris
        place(buf, sub(3.2, 38, 0.7), impact)                                    # sub-bass boom
        place(buf, load("g_fire.mp3"), 6.4, 0.12, fade_out=1.5)                 # fire far away on the end card
    else:
        buf = np.zeros((int(4.0 * SR), 2), np.float32)
        place(buf, wh2, 0.05, 0.45); place(buf, wh2, 0.32, 0.3)                # outlines draw
        place(buf, bell(440.0, 2.5, 1.8, 0.22), 1.25)                          # fill appears
        place(buf, wh3, 1.75, 0.5)                                             # second A turns
        place(buf, hit, 2.3, 0.8); place(buf, sub(1.7, 50), 2.45, 0.5)
        place(buf, bell(659.25, 2.0, 1.6, 0.28), 2.47)
    # gentle fade at the end
    k = int(0.45 * SR); buf[-k:] *= np.linspace(1, 0, k)[:, None]
    write(buf, os.path.join(ROOT, "build", "renders", f"{name}.wav"))

for n in sys.argv[1:]: concept(n)
