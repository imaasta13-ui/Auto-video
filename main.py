"""Automatic daily Hindi YouTube video pipeline.

Steps:
1. Pick the first unused topic from topics.txt (not present in used_topics.txt)
2. Write a ~40-second Hindi script (free, no paid API)
3. Create Hindi voiceover with edge-tts (hi-IN-MadhurNeural)
4. Render a 1280x720 MP4 video with a photo, big Hindi title, and gentle zoom
5. Upload to YouTube via Data API v3 (unless --dry-run)
6. Record the topic in used_topics.txt after successful upload
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional, Set

from script_generator import generate_script
from video_maker import make_video
from voice_generator import generate_voice
from youtube_uploader import upload_video

ROOT_DIR = Path(__file__).parent
TOPICS_FILE = ROOT_DIR / "topics.txt"
USED_TOPICS_FILE = ROOT_DIR / "used_topics.txt"
OUTPUT_DIR = ROOT_DIR / "output"

IST = timezone(timedelta(hours=5, minutes=30))


def _read_clean_lines(path: Path) -> List[str]:
    if not path.exists():
        return []
    lines: List[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        lines.append(line)
    return lines


def pick_next_topic(topics_file: Path, used_file: Path) -> Optional[str]:
    """Return the first topic in topics.txt that has not yet been used."""
    all_topics = _read_clean_lines(topics_file)
    used_set: Set[str] = {t.lower() for t in _read_clean_lines(used_file)}

    for topic in all_topics:
        if topic.lower() not in used_set:
            return topic
    return None


def mark_topic_used(used_file: Path, topic: str) -> None:
    """Append a completed topic to used_topics.txt."""
    if not used_file.exists():
        used_file.write_text(
            "# Ye file automatically update hoti hai. Used topics yahan record hote hain.\n",
            encoding="utf-8",
        )
    with used_file.open("a", encoding="utf-8") as f:
        f.write(f"{topic}\n")
    print(f"[Topics] '{topic}' ko '{used_file.name}' me save kar diya gaya.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-generate & upload a Hindi YouTube video.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Video banayein par YouTube par upload na karein aur used_topics.txt update na karein.",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=None,
        help="Optional custom topic (warna topics.txt se agla unused topic uthaya jayega).",
    )
    args = parser.parse_args()

    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    print(f"=== Auto-Video Pipeline Start ({now_ist}) ===")

    # 1. Pick unused topic
    if args.topic and args.topic.strip():
        topic = args.topic.strip()
        custom_topic = True
        print(f"[Topics] Custom topic mila: '{topic}'")
    else:
        topic = pick_next_topic(TOPICS_FILE, USED_TOPICS_FILE)
        custom_topic = False
        if not topic:
            print(
                "[Topics] topics.txt ke sabhi topics use ho chuke hain! "
                "Kripya topics.txt me naye topics add karein."
            )
            return 0
        print(f"[Topics] Chuna gaya unused topic: '{topic}'")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 2. Generate ~40-sec Hindi script
    result = generate_script(topic)
    (OUTPUT_DIR / "script.txt").write_text(result.script, encoding="utf-8")
    print(f"[Script] Title: {result.title}")
    print(f"[Script] Text : {result.script}\n")

    # 3. Generate Hindi voiceover (hi-IN-MadhurNeural)
    audio_path, duration = generate_voice(result.script, OUTPUT_DIR / "voice.mp3")

    # 4. Build 1280x720 video with photo + big Hindi title + gentle zoom effect
    display_title = result.topic if result.topic.endswith("?") else f"{result.topic}?"
    video_path = make_video(
        topic=display_title,
        audio_path=audio_path,
        audio_duration=duration,
        output_video_path=OUTPUT_DIR / "video.mp4",
        image_url=result.image_url,
        work_dir=OUTPUT_DIR,
    )

    metadata = {
        "topic": result.topic,
        "title": result.title,
        "hook": result.hook,
        "description": result.description,
        "tags": result.tags,
        "script_source": result.source,
        "safety_line_included": True,
        "word_count": len(result.script.split()),
        "audio_duration_sec": round(duration, 2),
        "video_path": str(video_path),
        "created_at_ist": now_ist,
        "dry_run": args.dry_run,
    }

    # 5. Upload to YouTube (unless --dry-run)
    if args.dry_run:
        print("\n[Dry Run] YouTube upload aur used_topics.txt update skip kiya gaya.")
        print(f"[Dry Run] Video preview file: {video_path}")
    else:
        upload_info = upload_video(
            video_path=video_path,
            title=result.title,
            description=result.description,
            tags=result.tags,
        )
        metadata["youtube"] = upload_info
        # 6. Mark topic as used only after successful upload
        if not custom_topic:
            mark_topic_used(USED_TOPICS_FILE, topic)

    (OUTPUT_DIR / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("=== Auto-Video Pipeline Complete ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
