"""Create a 1280x720 YouTube video with photo + big Hindi title + gentle zoom effect."""

from __future__ import annotations

import io
import math
import os
import random
import subprocess
from pathlib import Path
from typing import List, Optional

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

VIDEO_WIDTH = 1280
VIDEO_HEIGHT = 720
ZOOM_SOURCE_WIDTH = 2560
ZOOM_SOURCE_HEIGHT = 1440
FPS = 30
MAX_ZOOM = 1.12  # Halka aur smooth zoom effect (100% -> 112%)

USER_AGENT = "AutoVideoHindiBot/1.0 (https://github.com/imaasta13-ui/Auto-video)"
ASSETS_DIR = Path(__file__).parent / "assets"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-SemiBold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

LATIN_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]


def _find_hindi_font() -> str:
    """Pick the best installed bold Devanagari font."""
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return path
    try:
        res = subprocess.run(
            ["fc-match", "-f", "%{file}", "Noto Sans Devanagari:style=Bold"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        candidate = res.stdout.strip()
        if candidate and Path(candidate).exists():
            return candidate
    except Exception:
        pass
    raise FileNotFoundError(
        "Hindi font nahi mila. Ubuntu/GitHub Actions me 'fonts-noto-core' install karein."
    )


def _find_latin_font(fallback_path: str) -> str:
    """Pick a matching bold Latin font for MCB, RCCB, AC, LED, 1.5mm, etc."""
    for path in LATIN_FONT_CANDIDATES:
        if Path(path).exists():
            return path
    try:
        res = subprocess.run(
            ["fc-match", "-f", "%{file}", "Noto Sans:style=Bold"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        candidate = res.stdout.strip()
        if candidate and Path(candidate).exists():
            return candidate
    except Exception:
        pass
    return fallback_path


def _is_devanagari_char(ch: str) -> bool:
    """Return True for Devanagari block characters (including nukta/danda/matras)."""
    code = ord(ch)
    return (0x0900 <= code <= 0x097F) or (0xA8E0 <= code <= 0xA8FF) or ch in ("\u200c", "\u200d")


def _split_script_runs(text: str) -> List[tuple[str, bool]]:
    """Split text into contiguous (segment, is_devanagari) runs."""
    if not text:
        return []
    runs: List[tuple[str, bool]] = []
    cur_chars = [text[0]]
    cur_is_deva = _is_devanagari_char(text[0])
    for ch in text[1:]:
        is_deva = _is_devanagari_char(ch)
        if ch == " ":
            # Keep spaces attached to the current run for clean shaping/spacing.
            cur_chars.append(ch)
        elif is_deva == cur_is_deva:
            cur_chars.append(ch)
        else:
            runs.append(("".join(cur_chars), cur_is_deva))
            cur_chars = [ch]
            cur_is_deva = is_deva
    runs.append(("".join(cur_chars), cur_is_deva))
    return runs


def _measure_mixed_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    deva_font: ImageFont.FreeTypeFont,
    latin_font: ImageFont.FreeTypeFont,
) -> float:
    """Measure advance width of mixed Hindi + English text accurately."""
    total = 0.0
    for seg, is_deva in _split_script_runs(text):
        font = deva_font if is_deva else latin_font
        total += draw.textlength(seg, font=font)
    return total


def _draw_mixed_centered(
    draw: ImageDraw.ImageDraw,
    center_x: int,
    baseline_y: int,
    text: str,
    deva_font: ImageFont.FreeTypeFont,
    latin_font: ImageFont.FreeTypeFont,
    fill: tuple,
    stroke_width: int = 0,
    stroke_fill: tuple | None = None,
) -> None:
    """Draw mixed Devanagari + Latin text centered horizontally on a shared baseline."""
    total_w = _measure_mixed_width(draw, text, deva_font, latin_font)
    x = center_x - total_w / 2.0
    for seg, is_deva in _split_script_runs(text):
        font = deva_font if is_deva else latin_font
        draw.text(
            (x, baseline_y),
            seg,
            font=font,
            fill=fill,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill,
            anchor="ls",
        )
        x += draw.textlength(seg, font=font)


def _cover_crop(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Resize and center-crop an image to completely fill target_w x target_h."""
    img = img.convert("RGB")
    src_w, src_h = img.size
    target_ratio = target_w / target_h
    src_ratio = src_w / src_h

    if src_ratio > target_ratio:
        new_h = target_h
        new_w = int(round(new_h * src_ratio))
    else:
        new_w = target_w
        new_h = int(round(new_w / src_ratio))

    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def _create_gradient_background(width: int, height: int, seed_text: str) -> Image.Image:
    """Generate a rich, high-contrast dark gradient photo with soft glowing bokeh."""
    rng = random.Random(seed_text)
    palettes = [
        ((10, 20, 48), (28, 65, 118), (255, 184, 77)),   # Royal Blue + Gold
        ((24, 14, 46), (82, 34, 94), (255, 128, 102)),   # Deep Purple + Coral
        ((9, 34, 38), (18, 92, 92), (116, 235, 213)),    # Emerald Teal + Mint
        ((38, 16, 20), (112, 34, 44), (255, 204, 102)),  # Crimson + Warm Amber
        ((16, 24, 36), (44, 62, 80), (96, 185, 255)),    # Slate + Sky Glow
    ]
    top_c, bot_c, glow_c = rng.choice(palettes)

    base = Image.new("RGB", (width, height), top_c)
    draw = ImageDraw.Draw(base)

    # Diagonal-ish smooth vertical gradient
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(top_c[0] * (1 - t) + bot_c[0] * t)
        g = int(top_c[1] * (1 - t) + bot_c[1] * t)
        b = int(top_c[2] * (1 - t) + bot_c[2] * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Add soft ambient bokeh circles on a separate layer
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for _ in range(14):
        cx = rng.randint(0, width)
        cy = rng.randint(0, height)
        rad = rng.randint(int(height * 0.08), int(height * 0.30))
        alpha = rng.randint(18, 42)
        odraw.ellipse(
            (cx - rad, cy - rad, cx + rad, cy + rad),
            fill=(glow_c[0], glow_c[1], glow_c[2], alpha),
        )
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=90))
    composed = Image.alpha_composite(base.convert("RGBA"), overlay)

    # Subtle diagonal light streaks for visual depth during zoom
    streak = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(streak)
    for _ in range(5):
        x0 = rng.randint(-width // 3, width)
        w = rng.randint(80, 220)
        sdraw.polygon(
            [(x0, height), (x0 + w, height), (x0 + w + 520, 0), (x0 + 520, 0)],
            fill=(255, 255, 255, 10),
        )
    streak = streak.filter(ImageFilter.GaussianBlur(radius=30))
    composed = Image.alpha_composite(composed, streak)

    return composed.convert("RGB")


def _download_image(url: str) -> Optional[Image.Image]:
    """Download an image from a URL and validate its dimensions."""
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
        resp.raise_for_status()
        img = Image.open(io.BytesIO(resp.content))
        if img.width < 500 or img.height < 300:
            print(f"[Video] Image chhoti hai ({img.width}x{img.height}), skip kar rahe hain.")
            return None
        return img.convert("RGB")
    except Exception as exc:
        print(f"[Video] Photo download fail hua ({exc}), fallback use hoga.")
        return None


def _pick_local_asset(include_default: bool = True) -> Optional[Path]:
    """Pick an image from assets/ folder if the user provided one."""
    if not ASSETS_DIR.exists():
        return None
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    images = [
        p for p in sorted(ASSETS_DIR.iterdir())
        if p.is_file() and p.suffix.lower() in exts
    ]
    if not include_default:
        images = [p for p in images if not p.stem.lower().startswith("default_bg")]
    return random.choice(images) if images else None


def prepare_background_image(
    topic: str,
    image_url: Optional[str],
    output_path: Path,
) -> Path:
    """Prepare a sharp 2560x1440 background photo for smooth zoompan."""
    bg_mode = os.getenv("BG_MODE", "auto").strip().lower()
    img: Optional[Image.Image] = None

    if bg_mode == "local":
        local_path = _pick_local_asset(include_default=True)
        if local_path:
            print(f"[Video] Local photo use ho rahi hai: {local_path}")
            img = Image.open(local_path)
    else:
        # Priority: Wikipedia/topic photo -> custom user photo -> default_bg -> gradient
        if image_url:
            print(f"[Video] Topic photo download ho rahi hai...")
            img = _download_image(image_url)
        if img is None:
            custom = _pick_local_asset(include_default=False)
            if custom:
                print(f"[Video] Custom assets photo use ho rahi hai: {custom}")
                img = Image.open(custom)
        if img is None:
            default = _pick_local_asset(include_default=True)
            if default:
                print(f"[Video] Default assets photo use ho rahi hai: {default}")
                img = Image.open(default)

    if img is None:
        print("[Video] High-contrast gradient background generate ho raha hai.")
        img = _create_gradient_background(ZOOM_SOURCE_WIDTH, ZOOM_SOURCE_HEIGHT, topic)
    else:
        img = _cover_crop(img, ZOOM_SOURCE_WIDTH, ZOOM_SOURCE_HEIGHT)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="JPEG", quality=92)
    return output_path


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    deva_font: ImageFont.FreeTypeFont,
    latin_font: ImageFont.FreeTypeFont,
    max_width: int,
) -> List[str]:
    """Word-wrap mixed Hindi + English text to fit inside max_width pixels."""
    words = text.split()
    if not words:
        return []
    lines: List[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if _measure_mixed_width(draw, candidate, deva_font, latin_font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def create_title_overlay(title_text: str, output_path: Path) -> Path:
    """Create a transparent 1280x720 PNG with dark scrim and big crisp Hindi title."""
    font_path = _find_hindi_font()
    latin_font_path = _find_latin_font(font_path)
    has_raqm = features.check("raqm")
    print(
        f"[Video] Fonts: {Path(font_path).name} + {Path(latin_font_path).name} "
        f"| Devanagari shaping (raqm): {has_raqm}"
    )

    overlay = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Dark vignette scrim so white/gold title text is always crisp on any photo
    scrim = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    sdraw.rectangle([(0, 0), (VIDEO_WIDTH, VIDEO_HEIGHT)], fill=(6, 10, 20, 105))
    # Slightly darker band across center where the headline sits
    center_band = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(center_band)
    bdraw.rectangle([(0, 150), (VIDEO_WIDTH, VIDEO_HEIGHT - 150)], fill=(0, 0, 0, 80))
    center_band = center_band.filter(ImageFilter.GaussianBlur(radius=45))
    overlay = Image.alpha_composite(overlay, scrim)
    overlay = Image.alpha_composite(overlay, center_band)
    draw = ImageDraw.Draw(overlay)

    # Subtle outer gold frame accents (top & bottom bars)
    gold = (255, 199, 64, 255)
    draw.rectangle([(0, 0), (VIDEO_WIDTH, 8)], fill=gold)
    draw.rectangle([(0, VIDEO_HEIGHT - 8), (VIDEO_WIDTH, VIDEO_HEIGHT)], fill=gold)

    # Small category pill / channel label above title
    badge_text = os.getenv("VIDEO_BADGE", "इलेक्ट्रीशियन टिप्स").strip()
    badge_deva = ImageFont.truetype(font_path, 30)
    badge_latin = ImageFont.truetype(latin_font_path, 28)
    bw = int(_measure_mixed_width(draw, badge_text, badge_deva, badge_latin))
    b_bbox = draw.textbbox((0, 0), "क", font=badge_deva)
    bh = b_bbox[3] - b_bbox[1]
    pad_x, pad_y = 28, 12
    pill_x0 = (VIDEO_WIDTH - bw) // 2 - pad_x
    pill_x1 = (VIDEO_WIDTH + bw) // 2 + pad_x
    pill_y0 = 115
    pill_y1 = pill_y0 + bh + pad_y * 2
    draw.rounded_rectangle(
        [(pill_x0, pill_y0), (pill_x1, pill_y1)],
        radius=26,
        fill=(255, 184, 36, 235),
    )
    _draw_mixed_centered(
        draw,
        VIDEO_WIDTH // 2,
        pill_y0 + pad_y + badge_deva.getmetrics()[0] - 8,
        badge_text,
        badge_deva,
        badge_latin,
        fill=(15, 20, 35, 255),
    )

    # Auto-size big Hindi title (fits max 3 lines cleanly inside safe margins)
    max_text_width = int(VIDEO_WIDTH * 0.84)
    chosen_deva = None
    chosen_latin = None
    chosen_size = 42
    lines: List[str] = []
    line_spacing = 24
    for size in (86, 78, 70, 64, 58, 52, 46):
        df = ImageFont.truetype(font_path, size)
        lf = ImageFont.truetype(latin_font_path, int(round(size * 0.94)))
        wrapped = _wrap_text(draw, title_text.strip(), df, lf, max_text_width)
        line_h = int(size * 1.25)
        total_h = len(wrapped) * line_h + max(0, len(wrapped) - 1) * (line_spacing // 2)
        if len(wrapped) <= 3 and total_h <= 340:
            chosen_deva = df
            chosen_latin = lf
            chosen_size = size
            lines = wrapped
            line_spacing = int(size * 0.28)
            break

    if chosen_deva is None or chosen_latin is None:
        chosen_size = 42
        chosen_deva = ImageFont.truetype(font_path, chosen_size)
        chosen_latin = ImageFont.truetype(latin_font_path, int(round(chosen_size * 0.94)))
        lines = _wrap_text(draw, title_text.strip(), chosen_deva, chosen_latin, max_text_width)[:4]
        line_spacing = 14

    ascent, descent = chosen_deva.getmetrics()
    line_height = int(chosen_size * 1.15)
    total_block_h = line_height * len(lines) + line_spacing * max(0, len(lines) - 1)
    y_cursor = int((VIDEO_HEIGHT - total_block_h) / 2) + 12

    for line in lines:
        baseline_y = y_cursor + int(ascent * 0.85)
        # Soft drop shadow
        _draw_mixed_centered(
            draw,
            VIDEO_WIDTH // 2 + 4,
            baseline_y + 6,
            line,
            chosen_deva,
            chosen_latin,
            fill=(0, 0, 0, 210),
        )
        # Main bold crisp white text with subtle dark stroke
        _draw_mixed_centered(
            draw,
            VIDEO_WIDTH // 2,
            baseline_y,
            line,
            chosen_deva,
            chosen_latin,
            fill=(255, 255, 255, 255),
            stroke_width=3,
            stroke_fill=(10, 14, 24, 240),
        )
        y_cursor += line_height + line_spacing


    # Clean golden accent divider line below title
    line_w = 240
    bar_y = min(VIDEO_HEIGHT - 140, y_cursor + 18)
    draw.rounded_rectangle(
        [(VIDEO_WIDTH // 2 - line_w // 2, bar_y), (VIDEO_WIDTH // 2 + line_w // 2, bar_y + 7)],
        radius=4,
        fill=gold,
    )

    # Mandatory bottom safety reminder pill on every video
    safety_text = os.getenv(
        "VIDEO_SAFETY_TEXT",
        "बिजली का काम करने से पहले मेन स्विच बंद करें",
    ).strip()
    if safety_text:
        s_font = ImageFont.truetype(font_path, 26)
        s_bbox = draw.textbbox((0, 0), safety_text, font=s_font)
        sw = s_bbox[2] - s_bbox[0]
        sh = s_bbox[3] - s_bbox[1]
        spad_x, spad_y = 26, 10
        sy0 = VIDEO_HEIGHT - 88
        sy1 = sy0 + sh + spad_y * 2
        draw.rounded_rectangle(
            [(VIDEO_WIDTH // 2 - sw // 2 - spad_x, sy0), (VIDEO_WIDTH // 2 + sw // 2 + spad_x, sy1)],
            radius=20,
            fill=(18, 22, 34, 210),
            outline=(255, 199, 64, 200),
            width=2,
        )
        draw.text(
            (VIDEO_WIDTH // 2, sy0 + spad_y - s_bbox[1]),
            safety_text,
            font=s_font,
            fill=(255, 218, 102, 255),
            anchor="ma",
        )

    # Optional small channel watermark
    channel_name = os.getenv("CHANNEL_NAME", "").strip()
    if channel_name:
        wm_font = ImageFont.truetype(font_path, 22)
        draw.text(
            (VIDEO_WIDTH // 2, VIDEO_HEIGHT - 112),
            channel_name,
            font=wm_font,
            fill=(235, 240, 250, 215),
            anchor="mm",
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(output_path, format="PNG")
    return output_path


def make_video(
    topic: str,
    audio_path: Path | str,
    audio_duration: float,
    output_video_path: Path | str,
    image_url: Optional[str] = None,
    work_dir: Path | str | None = None,
) -> Path:
    """Build 1280x720 MP4 video with smooth photo zoom and crisp Hindi title."""
    audio_p = Path(audio_path)
    out_p = Path(output_video_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    tmp_dir = Path(work_dir) if work_dir else out_p.parent
    tmp_dir.mkdir(parents=True, exist_ok=True)

    bg_path = prepare_background_image(topic, image_url, tmp_dir / "bg_photo.jpg")
    overlay_path = create_title_overlay(topic, tmp_dir / "title_overlay.png"clips =("*.mp4"))
        clips = sorted(Path("assets").glob("*.mp4"))
        if clips:
        seg = max(4.0, (audio_duration + 0.8) / len(clips))
        inputs = []
        parts = []
        for i, c in enumerate(clips):
            inputs += ["-stream_loop", "-1", "-i", str(c)]
            parts.append(f"[{i}:v]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps={FPS},trim=duration={seg:.2f},setpts=PTS-STARTPTS,setsar=1[v{i}]")
        filt = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[bgv]"
        bg_video = tmp_dir / "bg_video.mp4"
        subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", filt, "-map", "[bgv]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(bg_video)], check=True)
        bg_path = bg_video

    # Add a tiny tail so narration never feels clipped abruptly.
    total_duration = audio_duration + 0.8
    total_frames = max(1, int(math.ceil(total_duration * FPS)))
    zoom_step = (MAX_ZOOM - 1.0) / max(1, total_frames)
    fade_out_start = max(0.5, total_duration - 0.6)

    # Zoom the oversampled 2560x1440 photo smoothly, then overlay razor-sharp text.
    filter_complex = (
                f"[0:v]scale={VIDEO_WIDTH}:{VIDEO_HEIGHT},fps={FPS},setsar=1[bg];"
        f"[bg][1:v]overlay=0:0:format=auto,"
        f"fade=t=in:st=0:d=0.4,"
        f"fade=t=out:st={fade_out_start:.2f}:d=0.6,"
        f"format=yuv420p[vout];"
        f"[2:a]apad=pad_dur=0.8,atrim=0:{total_duration:.2f}[aout]"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-stream_loop", "-1", "-i", str(bg_path),
        "-i", str(overlay_path),
        "-i", str(audio_p),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "23",
        "-r", str(FPS),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-movflags", "+faststart",
        "-t", f"{total_duration:.2f}",
        str(out_p),
    ]

    print(
        f"[Video] FFmpeg render shuru ({VIDEO_WIDTH}x{VIDEO_HEIGHT}, {FPS}fps, "
        f"{total_duration:.1f}s, halka zoom 100%->{int(MAX_ZOOM * 100)}%)..."
    )
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr[-1500:])
        raise RuntimeError(f"FFmpeg video render fail hua (exit {res.returncode}).")

    size_mb = out_p.stat().st_size / (1024 * 1024)
    print(f"[Video] Video ready: {out_p} ({size_mb:.2f} MB)")
    return out_p
