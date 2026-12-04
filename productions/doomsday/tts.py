import asyncio, json, sys, edge_tts
P = sys.argv[1]; VOICE = "en-GB-RyanNeural"
async def one(sid, text):
    c = edge_tts.Communicate(text, VOICE, rate="-4%", pitch="-4Hz", boundary="WordBoundary")
    audio, words = bytearray(), []
    async for ch in c.stream():
        if ch["type"] == "audio": audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            words.append({"t": ch["offset"] / 1e7, "d": ch["duration"] / 1e7, "w": ch["text"]})
    open(f"{P}/audio/{sid}.mp3", "wb").write(audio)
    return words
async def main():
    lines = json.load(open(f"{P}/narration.json", encoding="utf-8"))
    out = []
    for l in lines:
        for a in range(3):
            try:
                out.append({**l, "words": await one(l["id"], l["text"])}); break
            except Exception as e:
                print("retry", l["id"], e)
    json.dump(out, open(f"{P}/audio/words.json", "w", encoding="utf-8"), indent=1)
asyncio.run(main())
