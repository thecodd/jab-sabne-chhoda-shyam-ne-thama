import os
import math
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ART_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/a5b54679-24ee-4a0a-b4cb-b7c5d3303301"
OUT_DIR = "/home/antigravity/khuzaima_short"
W, H = 1080, 1920
FPS = 30
FRAMES_PER_SCENE = 150  # 5.0 seconds * 30 fps

SCENE_FILES = [
    os.path.join(ART_DIR, "scene_01_night_rain_1798551131975.jpg"),
    os.path.join(ART_DIR, "scene_02_muddy_road_1798551132107.jpg"),
    os.path.join(ART_DIR, "scene_03_altar_prayer_1798551193494.jpg"),
    os.path.join(ART_DIR, "scene_04_mother_touch_1798551225902.jpg"),
    os.path.join(ART_DIR, "scene_05_moonlight_sky_1798551227691.jpg"),
    os.path.join(ART_DIR, "scene_06_khatu_shyam_temple_1798551230549.jpg"),
]

def load_scene(path):
    img = Image.open(path).convert("RGB")
    return img.resize((W, H), Image.Resampling.LANCZOS)

def camera_transform(img, zoom, cx_frac, cy_frac):
    cw = W / zoom
    ch = H / zoom
    cx = cx_frac * W
    cy = cy_frac * H
    x0 = max(0.0, min(W - cw, cx - cw / 2.0))
    y0 = max(0.0, min(H - ch, cy - ch / 2.0))
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)

def apply_breathing(img_arr, t, center_y=0.62, amp=3.5, bob_freq=0.35):
    # Subtle vertical breathing/cloth motion in lower-mid body
    shift = amp * math.sin(2 * math.pi * bob_freq * t)
    if abs(shift) < 0.2:
        return img_arr
    out = img_arr.copy()
    y_start = int(H * 0.35)
    y_end = int(H * 0.90)
    dy = int(round(shift))
    if dy != 0:
        src_y0 = max(0, y_start - dy)
        src_y1 = min(H, y_end - dy)
        dst_y0 = src_y0 + dy
        dst_y1 = src_y1 + dy
        out[dst_y0:dst_y1] = (0.65 * img_arr[src_y0:src_y1] + 0.35 * img_arr[dst_y0:dst_y1]).astype(np.uint8)
    return out

def draw_blink(overlay, t, eye_coords, blink_times=(1.4, 3.7)):
    for bt in blink_times:
        dt = abs(t - bt)
        if dt < 0.09:
            alpha = int(190 * (1.0 - dt / 0.09))
            d = ImageDraw.Draw(overlay, "RGBA")
            for (ex, ey, ew, eh) in eye_coords:
                d.ellipse([ex - ew, ey - eh, ex + ew, ey + eh], fill=(138, 92, 62, alpha))
                d.line([ex - ew, ey, ex + ew, ey], fill=(28, 18, 12, alpha), width=4)

def draw_tear(overlay, t, start_x, start_y, max_drop=95, cycle=2.8):
    phase = (t % cycle) / cycle
    ty = start_y + phase * max_drop
    alpha = int(210 * math.sin(math.pi * phase))
    d = ImageDraw.Draw(overlay, "RGBA")
    d.ellipse([start_x - 4, ty - 7, start_x + 4, ty + 7], fill=(225, 242, 255, alpha))
    d.ellipse([start_x - 2, ty - 4, start_x + 2, ty], fill=(255, 255, 255, min(255, alpha + 40)))

def add_radial_glow(overlay, cx, cy, radius, color_rgb, intensity):
    d = ImageDraw.Draw(overlay, "RGBA")
    for step in range(4, 0, -1):
        r = radius * (step / 4.0)
        a = int(intensity * (1.0 - (step - 1) / 4.0) * 0.45)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*color_rgb, a))

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    raw_video = os.path.join(OUT_DIR, "video_raw.mp4")
    scenes = [load_scene(p) for p in SCENE_FILES]
    rng = np.random.default_rng(101)

    # Pre-generate particles
    rain_drops = [(rng.uniform(0.55 * W, 1.05 * W), rng.uniform(0.05 * H, 0.58 * H), rng.uniform(35, 75), rng.uniform(900, 1400)) for _ in range(95)]
    dust_motes = [(rng.uniform(0.05 * W, 0.95 * W), rng.uniform(0.1 * H, 0.9 * H), rng.uniform(2, 5), rng.uniform(15, 40), rng.uniform(0, 6.28)) for _ in range(45)]
    petals = []
    petal_colors = [(255, 165, 0), (255, 205, 35), (225, 55, 65), (255, 130, 20)]
    for i in range(55):
        petals.append((
            rng.uniform(0, W),
            rng.uniform(-H, H),
            rng.uniform(110, 210),
            rng.uniform(18, 42),
            rng.uniform(0, 6.28),
            rng.integers(8, 16),
            petal_colors[i % len(petal_colors)]
        ))

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        raw_video
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for s_idx in range(6):
        base_img = scenes[s_idx]
        base_arr = np.array(base_img)

        for f_idx in range(FRAMES_PER_SCENE):
            p = f_idx / (FRAMES_PER_SCENE - 1)  # 0.0 -> 1.0
            t = f_idx / FPS  # 0.0 -> 5.0

            # 1. Breathing / subtle body motion
            if s_idx == 1:
                # Walking bob
                frame_arr = apply_breathing(base_arr, t, amp=5.0, bob_freq=1.6)
            elif s_idx != 5:
                frame_arr = apply_breathing(base_arr, t, amp=3.0, bob_freq=0.35)
            else:
                frame_arr = base_arr

            frame_img = Image.fromarray(frame_arr)
            overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(overlay, "RGBA")

            # 2. Scene-specific 2D animation layers
            if s_idx == 0:
                # Scene 1: Night rain outside window + lightning + tear + diya flicker + blink
                for (rx0, ry0, rlen, rspd) in rain_drops:
                    ry = (ry0 + t * rspd) % (0.55 * H) + 0.06 * H
                    rx = rx0 - (ry - 0.06 * H) * 0.22
                    if 0.56 * W < rx < 0.99 * W and 0.07 * H < ry < 0.56 * H:
                        d.line([rx, ry, rx - rlen * 0.22, ry + rlen], fill=(195, 220, 255, 135), width=2)
                # Lightning flash
                for lt in (1.3, 3.8):
                    if abs(t - lt) < 0.14:
                        la = int(75 * (1.0 - abs(t - lt) / 0.14))
                        d.rectangle([0, 0, W, H], fill=(200, 220, 255, la))
                # Diya flicker
                flicker = 1.0 + 0.18 * math.sin(2 * math.pi * 6.5 * t) + 0.10 * math.cos(2 * math.pi * 11.3 * t)
                add_radial_glow(overlay, int(0.87 * W), int(0.67 * H), int(150 * flicker), (255, 175, 65), 110)
                draw_tear(overlay, t, int(0.42 * W), int(0.41 * H), max_drop=75, cycle=2.6)
                draw_blink(overlay, t, [(int(0.47 * W), int(0.365 * H), 16, 8), (int(0.545 * W), int(0.365 * H), 15, 8)])

            elif s_idx == 1:
                # Scene 2: Muddy village road - light drizzle/wind + puddle shimmer + blink
                for (mx, my, mr, mspd, mph) in dust_motes:
                    x = (mx - t * mspd * 2.2) % W
                    y = (my + t * mspd * 0.8 + 12 * math.sin(t * 2 + mph)) % H
                    d.line([x, y, x - 14, y + 18], fill=(235, 210, 175, 65), width=2)
                shimmer = int(30 + 25 * math.sin(2 * math.pi * 2.0 * t))
                d.ellipse([int(0.10 * W), int(0.70 * H), int(0.32 * W), int(0.75 * H)], fill=(255, 225, 180, shimmer))
                draw_blink(overlay, t, [(int(0.58 * W), int(0.35 * H), 15, 8)])

            elif s_idx == 2:
                # Scene 3: Khatu Shyam Ji altar - flickering diyas + curling incense smoke + tear + blink
                flicker1 = 1.0 + 0.16 * math.sin(2 * math.pi * 5.8 * t)
                flicker2 = 1.0 + 0.16 * math.cos(2 * math.pi * 7.1 * t)
                add_radial_glow(overlay, int(0.68 * W), int(0.58 * H), int(110 * flicker1), (255, 185, 70), 115)
                add_radial_glow(overlay, int(0.92 * W), int(0.58 * H), int(110 * flicker2), (255, 185, 70), 115)
                # Rising incense smoke wisps
                for s_strand in range(3):
                    pts = []
                    base_sx = int((0.83 + s_strand * 0.018) * W)
                    base_sy = int(0.63 * H)
                    for step in range(18):
                        sy = base_sy - step * 14
                        sx = base_sx + 18 * math.sin(t * 2.4 + step * 0.45 + s_strand * 1.5) - step * 0.8
                        pts.append((sx, sy))
                    d.line(pts, fill=(245, 240, 235, 70), width=4)
                draw_tear(overlay, t, int(0.42 * W), int(0.35 * H), max_drop=70, cycle=2.4)
                draw_blink(overlay, t, [(int(0.44 * W), int(0.32 * H), 15, 8), (int(0.50 * W), int(0.32 * H), 14, 8)])

            elif s_idx == 3:
                # Scene 4: Mother's touch - warm oil lamp flicker + floating dust motes + blink
                flicker = 1.0 + 0.15 * math.sin(2 * math.pi * 5.2 * t)
                add_radial_glow(overlay, int(0.90 * W), int(0.75 * H), int(180 * flicker), (255, 165, 55), 115)
                for (mx, my, mr, mspd, mph) in dust_motes[:25]:
                    x = (mx + 15 * math.sin(t * 0.9 + mph)) % W
                    y = (my - t * mspd * 0.5) % H
                    d.ellipse([x - mr, y - mr, x + mr, y + mr], fill=(255, 220, 145, 95))
                draw_tear(overlay, t, int(0.50 * W), int(0.36 * H), max_drop=70, cycle=2.7)
                draw_blink(overlay, t, [(int(0.54 * W), int(0.32 * H), 15, 8), (int(0.61 * W), int(0.32 * H), 14, 8)])

            elif s_idx == 4:
                # Scene 5: Night sky - parting clouds + expanding silver moonlight + tear + blink
                # Parting translucent clouds at top
                cloud_shift = int(p * 170)
                d.ellipse([-120 - cloud_shift, 40, 520 - cloud_shift, 310], fill=(22, 32, 48, int(150 * (1.0 - 0.5 * p))))
                d.ellipse([540 + cloud_shift, 30, 1200 + cloud_shift, 300], fill=(22, 32, 48, int(150 * (1.0 - 0.5 * p))))
                # Moonlight rays illuminating his face
                moon_alpha = int(45 + 65 * p)
                d.polygon([(int(0.68 * W), int(0.12 * H)), (int(0.28 * W), int(0.55 * H)), (int(0.68 * W), int(0.60 * H))],
                          fill=(210, 230, 255, moon_alpha))
                add_radial_glow(overlay, int(0.68 * W), int(0.12 * H), int(160 + 60 * p), (220, 238, 255), int(90 + 60 * p))
                draw_tear(overlay, t, int(0.45 * W), int(0.36 * H), max_drop=70, cycle=2.5)
                draw_blink(overlay, t, [(int(0.47 * W), int(0.315 * H), 15, 8), (int(0.54 * W), int(0.315 * H), 14, 8)])

            elif s_idx == 5:
                # Scene 6: Khatu Shyam Ji temple - divine golden aura + flickering diyas + falling flower petals
                aura_r = int(280 + 45 * math.sin(2 * math.pi * 0.4 * t))
                add_radial_glow(overlay, int(0.50 * W), int(0.42 * H), aura_r, (255, 215, 110), 95)
                # Flickering diyas along steps
                for (dx, dy) in [(0.11, 0.78), (0.89, 0.78), (0.18, 0.65), (0.82, 0.65), (0.31, 0.74), (0.69, 0.74)]:
                    fl = 1.0 + 0.16 * math.sin(2 * math.pi * 6.0 * t + dx * 10)
                    add_radial_glow(overlay, int(dx * W), int(dy * H), int(65 * fl), (255, 185, 60), 100)
                # Falling marigold & rose petals
                for (px0, py0, pspd, psway, pph, psize, pcol) in petals:
                    py = (py0 + t * pspd) % (H + 80) - 40
                    px = (px0 + psway * math.sin(t * 2.2 + pph)) % W
                    ang = t * 2.0 + pph
                    rx = psize * (0.6 + 0.4 * abs(math.cos(ang)))
                    ry = psize * 0.65
                    d.ellipse([px - rx, py - ry, px + rx, py + ry], fill=(*pcol, 225))

            composited = Image.alpha_composite(frame_img.convert("RGBA"), overlay).convert("RGB")

            # 3. Cinematic camera movement
            if s_idx == 0:
                cam = camera_transform(composited, 1.00 + 0.11 * p, 0.50, 0.40)
            elif s_idx == 1:
                cam = camera_transform(composited, 1.08, 0.46 + 0.08 * p, 0.46)
            elif s_idx == 2:
                cam = camera_transform(composited, 1.00 + 0.10 * p, 0.52 + 0.03 * p, 0.44)
            elif s_idx == 3:
                drift_x = 0.008 * math.sin(2 * math.pi * 0.4 * t)
                cam = camera_transform(composited, 1.02 + 0.08 * p, 0.50 + drift_x, 0.42)
            elif s_idx == 4:
                cam = camera_transform(composited, 1.03 + 0.09 * p, 0.50, 0.46 - 0.08 * p)
            else:
                cam = camera_transform(composited, 1.00 + 0.12 * p, 0.50, 0.48 - 0.04 * p)

            proc.stdin.write(cam.tobytes())

        print(f"Rendered scene {s_idx + 1}/6 ({FRAMES_PER_SCENE} frames)")

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed with code {proc.returncode}")
    print(f"Saved raw 30s video: {raw_video}")

if __name__ == "__main__":
    main()
