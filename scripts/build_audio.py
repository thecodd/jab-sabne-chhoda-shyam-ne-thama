import asyncio
import json
import os
import subprocess
import numpy as np
from scipy.io import wavfile
import edge_tts

OUT_DIR = "/home/antigravity/khuzaima_short"
os.makedirs(OUT_DIR, exist_ok=True)

SCRIPT_LINES = [
    "अंधेरी रात, बाहर बरसता पानी, और कमरे में अकेला वो टूटा हुआ था।",
    "रास्तों पर भीड़ थी, पर मुसीबत में हर कोई उससे मुँह मोड़कर चला गया।",
    "थक-हारकर वो श्याम बाबा के आगे झुका, और बहते आँसुओं से बस अर्ज़ी लगाई।",
    "माँ ने सिर पर हाथ रखकर पूछा— बेटा, अब तेरा कौन है? वो चुप रहा।",
    "उसने आसमान की ओर हाथ जोड़े, बादल छंटे, और चाँदनी ने उसका चेहरा थाम लिया।",
    "क्योंकि जब दुनिया ने साथ छोड़ा, तब खाटू श्याम ने खुद उसका हाथ थामा।",
]

async def gen_tts_line(text, out_mp3, rate="-4%"):
    communicate = edge_tts.Communicate(text, "hi-IN-MadhurNeural", rate=rate, boundary="WordBoundary")
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "text": chunk["text"],
                    "offset_s": chunk["offset"] / 1e7,
                    "duration_s": chunk["duration"] / 1e7,
                })
    return words

async def generate_voiceover():
    # Generate each of the 6 lines and place them in their 5-second scene slots (0, 5, 10, 15, 20, 25)
    # so every scene is 100% synchronized with its narration!
    all_words = []
    line_files = []
    for idx, line in enumerate(SCRIPT_LINES):
        mp3_path = os.path.join(OUT_DIR, f"line_{idx+1:02d}.mp3")
        wav_path = os.path.join(OUT_DIR, f"line_{idx+1:02d}.wav")
        words = await gen_tts_line(line, mp3_path, rate="+2%")
        # Probe duration
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", mp3_path],
            capture_output=True, text=True, check=True
        )
        dur = float(res.stdout.strip())
        # If longer than 4.7s, speed up slightly so it fits inside the 5.0s scene slot cleanly
        tempo = 1.0
        if dur > 4.65:
            tempo = dur / 4.55
            subprocess.run(
                ["ffmpeg", "-y", "-i", mp3_path, "-filter:a", f"atempo={tempo:.4f}", "-ar", "44100", "-ac", "2", wav_path],
                check=True, capture_output=True
            )
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-i", mp3_path, "-ar", "44100", "-ac", "2", wav_path],
                check=True, capture_output=True
            )
        slot_start = idx * 5.0 + 0.2
        for w in words:
            all_words.append({
                "text": w["text"],
                "start": slot_start + w["offset_s"] / tempo,
                "end": slot_start + (w["offset_s"] + w["duration_s"]) / tempo,
            })
        line_files.append((wav_path, slot_start))
        print(f"Line {idx+1}: raw={dur:.2f}s, tempo={tempo:.2f}, words={len(words)}")

    # Mix all 6 lines into a single 30.0s voice.wav
    sr = 44100
    voice_buf = np.zeros((30 * sr, 2), dtype=np.float32)
    for wav_path, slot_start in line_files:
        _, data = wavfile.read(wav_path)
        if data.dtype == np.int16:
            data = data.astype(np.float32) / 32768.0
        start_idx = int(slot_start * sr)
        end_idx = min(start_idx + len(data), 30 * sr)
        voice_buf[start_idx:end_idx] += data[:end_idx - start_idx]

    voice_out = os.path.join(OUT_DIR, "voice.wav")
    wavfile.write(voice_out, sr, np.clip(voice_buf * 32767, -32768, 32767).astype(np.int16))
    with open(os.path.join(OUT_DIR, "words.json"), "w", encoding="utf-8") as f:
        json.dump(all_words, f, ensure_ascii=False, indent=2)
    print(f"Saved voice.wav and {len(all_words)} word timestamps.")

def generate_devotional_music():
    sr = 44100
    dur = 30.0
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    rng = np.random.default_rng(42)

    # Raag Bhupali / Yaman devotional scale in C# / D (D4 = 293.66 Hz)
    # Notes: D4, E4, F#4, A4, B4, D5, E5, F#5
    freqs = {
        "D3": 146.83, "A3": 220.00, "B3": 246.94,
        "D4": 293.66, "E4": 329.63, "F#4": 369.99, "A4": 440.00, "B4": 493.88,
        "D5": 587.33, "E5": 659.25, "F#5": 739.99
    }

    music_L = np.zeros_like(t)
    music_R = np.zeros_like(t)

    # 1. Warm Tanpura / Sarangi-like drone pad (D3 + A3 + D4 soft)
    drone = (
        0.22 * np.sin(2 * np.pi * freqs["D3"] * t) +
        0.14 * np.sin(2 * np.pi * freqs["A3"] * t) +
        0.08 * np.sin(2 * np.pi * freqs["D4"] * t + 0.4 * np.sin(2 * np.pi * 0.25 * t))
    )
    # Swell envelope: gentle in 0-10s, richer in 10-20s, emotional peak in 20-29s
    swell = np.interp(t, [0, 2, 10, 18, 22, 28, 30], [0.25, 0.45, 0.55, 0.60, 0.85, 0.90, 0.0])
    music_L += drone * swell * 0.35
    music_R += drone * swell * 0.35

    # 2. Felt Acoustic Piano gentle arpeggios every 1.25s
    arp_notes = ["D4", "A4", "F#4", "E4", "D4", "B4", "A4", "F#4"] * 3
    for i, note in enumerate(arp_notes):
        t0 = i * 1.25
        if t0 >= 28.5:
            break
        mask = (t >= t0) & (t < t0 + 2.2)
        dt = t[mask] - t0
        f = freqs[note] * 0.5  # warm lower-mid octave
        env = np.minimum(dt / 0.015, 1.0) * np.exp(-dt * 2.1)
        tone = (np.sin(2 * np.pi * f * dt) + 0.35 * np.sin(4 * np.pi * f * dt) * np.exp(-dt * 4.0)) * env
        pan = 0.42 if i % 2 == 0 else 0.58
        music_L[mask] += tone * (1.0 - pan) * 0.32
        music_R[mask] += tone * pan * 0.32

    # 3. Expressive Bansuri Flute phrases (emotional, breathy vibrato)
    flute_phrases = [
        # (start, duration, freq_start, freq_end, amp)
        (1.0, 2.6, freqs["A4"], freqs["F#4"], 0.28),
        (5.5, 2.8, freqs["E4"], freqs["D4"], 0.26),
        (10.8, 3.0, freqs["F#4"], freqs["A4"], 0.30),
        (15.6, 2.8, freqs["B4"], freqs["A4"], 0.28),
        (20.5, 3.4, freqs["A4"], freqs["D5"], 0.36),
        (25.0, 3.5, freqs["D5"], freqs["F#5"], 0.38),
    ]
    breath_noise = rng.normal(0, 0.025, len(t))
    for t0, fd, f1, f2, amp in flute_phrases:
        mask = (t >= t0) & (t < t0 + fd)
        dt = t[mask] - t0
        glide = np.minimum(dt / 0.45, 1.0)
        f_inst = f1 + (f2 - f1) * (0.5 - 0.5 * np.cos(np.pi * glide))
        vib = 1.0 + 0.008 * np.sin(2 * np.pi * 5.2 * dt) * np.minimum(dt / 0.6, 1.0)
        phase = 2 * np.pi * np.cumsum(f_inst * vib) / sr
        env = np.sin(np.pi * np.clip(dt / fd, 0, 1)) ** 0.7
        flute_sig = (np.sin(phase) + 0.18 * np.sin(2 * phase) + breath_noise[mask] * 0.8) * env * amp
        music_L[mask] += flute_sig * 0.55
        music_R[mask] += flute_sig * 0.45

    # 4. Subtle Temple Bells (ghanti) at Scene 3 (10.3s) and Scene 6 (25.1s, 27.3s)
    for bt in [10.3, 25.1, 27.3]:
        mask = (t >= bt) & (t < bt + 2.8)
        dt = t[mask] - bt
        # Metallic partials
        bell = (
            0.50 * np.sin(2 * np.pi * 1174.66 * dt) * np.exp(-dt * 1.8) +
            0.30 * np.sin(2 * np.pi * 2349.32 * dt) * np.exp(-dt * 2.8) +
            0.18 * np.sin(2 * np.pi * 3135.96 * dt) * np.exp(-dt * 4.0)
        ) * np.minimum(dt / 0.005, 1.0)
        music_L[mask] += bell * 0.14
        music_R[mask] += bell * 0.16

    # Global fade out last 1.5s
    fade = np.where(t > 28.5, np.maximum(0.0, (30.0 - t) / 1.5), 1.0)
    stereo = np.stack([music_L * fade, music_R * fade], axis=1)
    peak = np.max(np.abs(stereo)) + 1e-6
    stereo = stereo / peak * 0.85
    wavfile.write(os.path.join(OUT_DIR, "music.wav"), sr, (stereo * 32767).astype(np.int16))
    print("Saved music.wav (30.0s)")

if __name__ == "__main__":
    asyncio.run(generate_voiceover())
    generate_devotional_music()
