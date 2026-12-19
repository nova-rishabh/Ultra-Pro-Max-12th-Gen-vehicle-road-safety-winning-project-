"""Draft voice-over and captions for the submission video: python animation/submission/scripts/make_voice.py

Reads animation/submission/voice/lines.json. For each line, runs the HyperFrames local TTS (Kokoro, on this
machine) into animation/submission/assets/voice/<id>.wav, then writes compositions/sv-captions.html: one caption
group per phrase, timed across the line by character count, starting at the line's "at" second.

  --captions-only   skip TTS, reuse the existing wav files (for retiming)
  --only=v01,v12    regenerate only these lines
  HF_CLI            command that runs the HyperFrames CLI (default: "npx hyperframes")

The voice is a placeholder for a human take; the captions stay valid for any take that keeps the
words and the "at" times.
"""

from __future__ import annotations

import html
import json
import os
import re
import shlex
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
LINES = PROJECT / "voice" / "lines.json"
VOICE_DIR = PROJECT / "assets" / "voice"
CAPTIONS = PROJECT / "compositions" / "sv-captions.html"
MAX_WORDS = 9          # words per caption group
LEAD_S = 0.05          # caption opens this much before its words
TAIL_S = 0.25          # and closes this much after the line ends (last group only)


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def tts(line: dict, voice: str, speed: float) -> Path:
    out = VOICE_DIR / f"{line['id']}.wav"
    cli = shlex.split(os.environ.get("HF_CLI", "npx hyperframes"))
    subprocess.run([*cli, "tts", line["say"], "--voice", voice, "--speed", str(speed), "--output", str(out)],
                   check=True, cwd=PROJECT)
    return out


def phrases(text: str) -> list[str]:
    """Split at sentence ends and commas, then cap each group at MAX_WORDS."""
    parts: list[str] = []
    for p in (p.strip() for p in re.split(r"(?<=[.,:;])\s+", text)):
        words = p.split()
        if not words:
            continue
        n = -(-len(words) // MAX_WORDS)            # balanced chunks, none longer than MAX_WORDS
        size = -(-len(words) // n)
        parts += [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    groups: list[str] = []
    for p in parts:
        # join a part to the open group when both fit and the group does not end a sentence
        if groups and not groups[-1].endswith((".", "?", "!")) \
                and len(groups[-1].split()) + len(p.split()) <= MAX_WORDS:
            groups[-1] += " " + p
        else:
            groups.append(p)
    return groups


def caption_clips(lines: list[dict]) -> list[tuple[str, float, float, str]]:
    clips = []
    for line in lines:
        dur = wav_seconds(VOICE_DIR / f"{line['id']}.wav")
        groups = phrases(line["caption"])
        weights = [len(g) + 6 for g in groups]
        t = float(line["at"])
        for i, g in enumerate(groups):
            d = dur * weights[i] / sum(weights)
            end = t + d + (TAIL_S if i == len(groups) - 1 else 0)
            lead = LEAD_S if i == 0 else 0.0   # only the first group opens early, so groups never overlap
            clips.append((f"cap-{line['id']}-{i}", round(t - lead, 2), round(end - t + lead, 2), g))
            t += d
    return clips


def write_captions(clips: list[tuple[str, float, float, str]], total: float) -> None:
    rows = "\n".join(
        f'    <div id="{cid}" class="cap clip" data-start="{s}" data-duration="{d}"><span>{html.escape(text)}</span></div>'
        for cid, s, d, text in clips)
    CAPTIONS.write_text(f"""<template>
  <!-- Written by animation/scripts/make_voice.py from voice/lines.json. Edit the lines, then re-run. -->
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    .cap {{ position: absolute; left: 0; right: 0; bottom: 46px; text-align: center; overflow: visible; }}
    .cap span {{ display: inline-block; max-width: 1500px; padding: 12px 26px; border-radius: 18px;
      background: rgba(29, 29, 31, 0.84); color: #ffffff; font-family: Inter, sans-serif; font-size: 34px;
      font-weight: 500; line-height: 1.3; letter-spacing: -0.005em; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1920" data-height="1080" data-layout-allow-caption-zone>
{rows}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    document.querySelectorAll("#root .cap").forEach((el) => {{
      const s = parseFloat(el.dataset.start), d = parseFloat(el.dataset.duration);
      const span = el.querySelector("span");
      tl.fromTo(span, {{ opacity: 0, y: 8 }}, {{ opacity: 1, y: 0, duration: 0.18, ease: "power2.out" }}, s);
      tl.to(span, {{ opacity: 0, duration: 0.12, ease: "power2.in" }}, s + d - 0.12);
    }});
    tl.set({{}}, {{}}, {total});
    window.__timelines["captions"] = tl;
  </script>
</template>
""")


def main() -> None:
    spec = json.loads(LINES.read_text())
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--only=")), None)
    if "--captions-only" not in sys.argv:
        for line in spec["lines"]:
            if only is None or line["id"] in only:
                tts(line, spec["voice"], spec["speed"])
    for line in spec["lines"]:
        dur = wav_seconds(VOICE_DIR / f"{line['id']}.wav")
        print(f"{line['id']}  at {line.get('at', '?'):>6}  {dur:5.2f} s  ends {float(line.get('at', 0)) + dur:6.2f}")
    if all("at" in line for line in spec["lines"]):
        write_captions(caption_clips(spec["lines"]), spec.get("total", 118))
        print(f"wrote {CAPTIONS.relative_to(PROJECT)}")


if __name__ == "__main__":
    main()
