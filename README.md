# Jab Sabne Chhoda, Shyam Ne Thama

30-second animated Hindi devotional YouTube Short (`1080x1920`, `30 FPS`, `30.00s`, H.264 + AAC 192k) with burned-in Devanagari subtitles.

## Output
- **Final Video:** [`final_jab_sabne_chhoda_shyam_ne_thama.mp4`](./final_jab_sabne_chhoda_shyam_ne_thama.mp4)
- **QC Contact Sheet:** [`qc_contact_sheet.jpg`](./qc_contact_sheet.jpg)

## Pipeline (`scripts/`)
1. `build_audio.py` — Synthesizes Hindi voiceover (`hi-IN-MadhurNeural` via `edge-tts`) with word-level timestamps and composes a 30s devotional underscore (bansuri flute, piano, tanpura/sarangi pad, temple bells).
2. `render_video.py` — Renders 900 frames at 30 FPS (`1080x1920`) with 2D animation layers (rain, lightning, blinking, breathing, diya flicker, incense smoke, parting storm clouds, moonlight, falling marigold/rose petals, and camera motion).
3. `assemble_final.py` — Generates `subtitles.ass`, normalizes voiceover (`-14 LUFS`), sidechain-ducks music, burns in Devanagari subtitles, and exports `final_jab_sabne_chhoda_shyam_ne_thama.mp4`.
