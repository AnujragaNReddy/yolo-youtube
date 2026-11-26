"""Transcribe every productions/sources/<id>/source.mp4 with faster-whisper: writes source.srt (sentence-ish cues)
and words.json (word timings) next to it, plus the video's size/duration in info.json."""
import json
import subprocess
from pathlib import Path

from faster_whisper import WhisperModel

HERE = Path(__file__).resolve().parent
MODELS = Path(r"D:\NAG-CODE\Yolo-Jarvis\backend\data\models")


def stamp(s: float) -> str:
    return f"{int(s // 3600):02}:{int(s % 3600 // 60):02}:{int(s % 60):02},{int(round(s % 1 * 1000)):03}"


def main() -> None:
    model = WhisperModel("small.en", device="cpu", compute_type="int8", download_root=str(MODELS))
    for src in sorted((HERE / "sources").glob("*/source.mp4")):
        d = src.parent
        if (d / "words.json").exists():
            continue
        segs, _ = model.transcribe(str(src), language="en", word_timestamps=True, vad_filter=True, beam_size=5)
        words, cues = [], []
        for s in segs:
            ws = [{"w": w.word.strip(), "a": round(w.start, 2), "b": round(w.end, 2)} for w in (s.words or [])]
            words += ws
            cues.append((s.start, s.end, s.text.strip()))
        (d / "words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
        (d / "source.srt").write_text("\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n" for i, (a, b, t) in enumerate(cues, 1)),
                                      encoding="utf-8")
        print(f"{d.name}: {len(words)} words, {len(cues)} cues", flush=True)


if __name__ == "__main__":
    main()
