"""Download freely licensed cast photos (each actor's Wikipedia lead image, hosted on Commons), keeping only
CC-BY / CC-BY-SA / CC0 / public-domain files, and record the credit line each licence requires."""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "cast"
UA = {"User-Agent": "yolo-video-research/1.0 (personal documentary project)"}

CAST = [  # (Wikipedia article, character)
    ("Robert Downey Jr.", "Doctor Doom"), ("Chris Evans (actor)", "Steve Rogers"), ("Chris Hemsworth", "Thor"),
    ("Pedro Pascal", "Reed Richards"), ("Vanessa Kirby", "Sue Storm"), ("Joseph Quinn", "Johnny Storm"),
    ("Ebon Moss-Bachrach", "Ben Grimm"), ("Anthony Mackie", "Captain America (Sam Wilson)"),
    ("Florence Pugh", "Yelena Belova"), ("Sebastian Stan", "Bucky Barnes"), ("Tom Hiddleston", "Loki"),
    ("Letitia Wright", "Black Panther (Shuri)"), ("Paul Rudd", "Ant-Man"), ("Lewis Pullman", "Sentry"),
    ("Patrick Stewart", "Professor X"), ("Ian McKellen", "Magneto"), ("James Marsden", "Cyclops"),
    ("Channing Tatum", "Gambit"), ("Elizabeth Olsen", "Scarlet Witch"), ("Simu Liu", "Shang-Chi"),
    ("Hayley Atwell", "Peggy Carter"), ("David Harbour", "Red Guardian"), ("Kelsey Grammer", "Beast"),
]
FREE = re.compile(r"^(CC BY(-SA)? [0-9.]+|CC0|Public domain|PD)", re.I)


def get(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=UA)
    for a in range(4):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            time.sleep(10 * (a + 1))
    raise RuntimeError(url)


def main():
    OUT.mkdir(exist_ok=True)
    credits = []
    for article, role in CAST:
        d = get("https://en.wikipedia.org/w/api.php", {"action": "query", "titles": article, "prop": "pageimages",
                                                        "piprop": "name", "format": "json", "redirects": 1})
        page = list(d["query"]["pages"].values())[0]
        fname = page.get("pageimage")
        if not fname:
            print(f"  {article}: no lead image"); continue
        m = get("https://commons.wikimedia.org/w/api.php", {"action": "query", "titles": f"File:{fname}", "prop": "imageinfo",
                                                             "iiprop": "url|extmetadata", "iiurlwidth": 1200, "format": "json"})
        p = list(m["query"]["pages"].values())[0]
        if "imageinfo" not in p:
            print(f"  {article}: image not on Commons (likely non-free), skipped"); continue
        ii = p["imageinfo"][0]; md = ii["extmetadata"]
        clean = lambda k: re.sub(r"<[^>]+>", "", md.get(k, {}).get("value", "")).strip()
        lic = clean("LicenseShortName")
        if not FREE.match(lic):
            print(f"  {article}: licence {lic!r}, skipped"); continue
        actor = article.split(" (")[0]
        dst = OUT / (re.sub(r"[^A-Za-z]+", "_", actor).strip("_") + ".jpg")
        urllib.request.urlretrieve(ii.get("thumburl") or ii["url"], dst) if False else \
            dst.write_bytes(urllib.request.urlopen(urllib.request.Request(ii.get("thumburl") or ii["url"], headers=UA), timeout=60).read())
        credits.append({"actor": actor, "role": role, "file": dst.name, "licence": lic, "author": clean("Artist")[:120],
                        "source": f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(fname)}"})
        print(f"  {actor:22} {lic:14} {clean('Artist')[:40]}")
        time.sleep(2)
    json.dump(credits, open(HERE / "cast_credits.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(credits), "photos")


if __name__ == "__main__":
    main()
