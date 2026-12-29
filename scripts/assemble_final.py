import json
import os
import subprocess

OUT_DIR = "/home/antigravity/khuzaima_short"
FINAL_MP4 = "/home/antigravity/final_jab_sabne_chhoda_shyam_ne_thama.mp4"

def fmt_ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def build_ass():
    with open(os.path.join(OUT_DIR, "words.json"), "r", encoding="utf-8") as f:
        words = json.load(f)

    # Group 1-3 words at a time, never crossing a 5-second scene boundary
    chunks = []
    i = 0
    while i < len(words):
        scene_idx = int(words[i]["start"] // 5.0)
        take = 2 if (i + 1 < len(words) and int(words[i + 1]["start"] // 5.0) == scene_idx) else 1
        if take == 2 and i + 2 < len(words) and int(words[i + 2]["start"] // 5.0) == scene_idx and len(words[i]["text"]) <= 2:
            take = 3
        group = words[i:i + take]
        text = " ".join(w["text"] for w in group)
        start = group[0]["start"]
        end = group[-1]["end"]
        scene_end = (scene_idx + 1) * 5.0 - 0.05
        if i + take < len(words) and int(words[i + take]["start"] // 5.0) == scene_idx:
            next_start = words[i + take]["start"]
            end = min(max(end, start + 0.25), next_start)
        else:
            end = min(max(end, start + 0.25), scene_end)
        chunks.append((start, end, text))
        i += take

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans Devanagari,68,&H000AD6FF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for st, en, txt in chunks:
        anim = r"{\fscx100\fscy100\t(0,50,\fscx110\fscy110)\t(50,100,\fscx100\fscy100)}"
        lines.append(f"Dialogue: 0,{fmt_ass_time(st)},{fmt_ass_time(en)},Default,,0,0,0,,{anim}{txt}")

    ass_path = os.path.join(OUT_DIR, "subtitles.ass")
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")
    print(f"Wrote {len(lines)} subtitle events to {ass_path}")
    return ass_path

def mix_and_export(ass_path):
    raw_video = os.path.join(OUT_DIR, "video_raw.mp4")
    voice_wav = os.path.join(OUT_DIR, "voice.wav")
    music_wav = os.path.join(OUT_DIR, "music.wav")
    mixed_audio = os.path.join(OUT_DIR, "audio_mix.wav")

    # 1. Normalize voice to -14 LUFS, duck music 20dB under voice + sidechaincompress
    filter_complex = (
        "[0:a]loudnorm=I=-14:TP=-1.5:LRA=11[v];"
        "[1:a]volume=-18dB,afade=t=out:st=28.5:d=1.5[m];"
        "[v]asplit=2[v1][v2];"
        "[m][v1]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=250[ducked];"
        "[v2][ducked]amix=inputs=2:duration=first:normalize=0[out]"
    )
    subprocess.run([
        "ffmpeg", "-y",
        "-i", voice_wav, "-i", music_wav,
        "-filter_complex", filter_complex,
        "-map", "[out]", "-t", "30.0", "-ar", "44100", "-ac", "2",
        mixed_audio
    ], check=True)

    # 2. Burn subtitles and combine video + audio
    subprocess.run([
        "ffmpeg", "-y",
        "-i", raw_video, "-i", mixed_audio,
        "-vf", f"ass={ass_path}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k",
        "-t", "30.0",
        FINAL_MP4
    ], check=True)

    # 3. Generate 1fps contact sheet for QC (30 frames -> 6x5)
    qc_sheet = os.path.join(OUT_DIR, "qc_contact_sheet.jpg")
    subprocess.run([
        "ffmpeg", "-y", "-i", FINAL_MP4,
        "-vf", "fps=1,scale=270:480,tile=6x5",
        "-frames:v", "1",
        qc_sheet
    ], check=True)

    # 4. Probe final output
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,r_frame_rate,codec_name",
        "-of", "default=noprint_wrappers=1", FINAL_MP4
    ], capture_output=True, text=True, check=True)
    print("FINAL MP4 PROBE:\n" + probe.stdout)

if __name__ == "__main__":
    ass = build_ass()
    mix_and_export(ass)
