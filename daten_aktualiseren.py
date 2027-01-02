
import re
import unicodedata
from difflib import SequenceMatcher
from urllib.parse import quote

import requests

BASE_URL = "https://raw.githubusercontent.com/ziggyplays/mainrepo/refs/heads/main/een.m3u"
SOURCE_URL = "https://raw.githubusercontent.com/leanhhu061206/LIVETV/refs/heads/main/world.m3u"

PROXY = "https://letzmy.dpdns.org/manifest.m3u8?url="
OUTPUT = "zwee.m3u"

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 15


def fetch(url):
    r = requests.get(url, headers=HEADERS, timeout=45)
    r.raise_for_status()
    return r.text


def parse(text):
    entries = []
    header = []
    current = None

    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()

        if not line:
            continue

        if line.startswith("#EXTM3U"):
            if not entries:
                header = [raw]
            continue

        if line.startswith("#EXTINF:"):
            current = {
                "meta": [raw],
                "url": "",
                "name": "",
                "id": ""
            }
            comma = line.rfind(",")
            if comma >= 0:
                current["name"] = line[comma + 1:].strip()

            m = re.search(r'tvg-id="([^"]*)"', line, re.I)
            if m:
                current["id"] = m.group(1).strip()

        elif line.startswith("#"):
            if current:
                current["meta"].append(raw)
            else:
                header.append(raw)

        elif current:
            current["url"] = line
            entries.append(current)
            current = None

    return header, entries


def normalize(name):
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode().lower()
    name = re.sub(
        r"\b(4k|uhd|fhd|full hd|hd|sd|1080p|720p|2160p)\b",
        " ", name
    )
    return " ".join(re.sub(r"[^a-z0-9]", " ", name).split())


def quality(entry):
    text = (entry["name"] + " " + entry["url"]).lower()

    if re.search(r"\b(4k|uhd|2160p)\b", text):
        return 2160
    if re.search(r"\b(fhd|1080p|1080)\b", text):
        return 1080
    if re.search(r"\b(hd|720p|720)\b", text):
        return 720
    return 0


def hls_quality(url):
    try:
        with requests.get(
            url, headers=HEADERS,
            timeout=TIMEOUT, stream=True
        ) as r:
            if r.status_code != 200:
                return 0, 0

            best = (0, 0)
            total = 0

            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue

                total += len(line)
                if total > 200000:
                    break

                if line.startswith("#EXT-X-STREAM-INF"):
                    res = re.search(r"RESOLUTION=\d+x(\d+)", line)
                    bw = re.search(r"BANDWIDTH=(\d+)", line)

                    candidate = (
                        int(res.group(1)) if res else 0,
                        int(bw.group(1)) if bw else 0
                    )
                    best = max(best, candidate)

            return best

    except requests.RequestException:
        return 0, 0


def find_best(base, sources):
    base_id = base["id"].casefold()
    base_name = normalize(base["name"])

    candidates = []

    for item in sources:
        source_id = item["id"].casefold()
        source_name = normalize(item["name"])

        if base_id and source_id and base_id == source_id:
            similarity = 1.0
        elif base_name and source_name:
            similarity = SequenceMatcher(
                None, base_name, source_name
            ).ratio()
        else:
            continue

        if similarity >= 0.90:
            candidates.append((similarity, item))

    if not candidates:
        return None

    candidates.sort(key=lambda x: x[0], reverse=True)
    best_similarity = candidates[0][0]

    candidates = [
        item for score, item in candidates
        if score >= max(0.94, best_similarity - 0.02)
    ]

    scored = []

    for item in candidates[:8]:
        height, bandwidth = hls_quality(item["url"])

        # La résolution HLS réelle prime sur le nom du flux.
        resolution = height if height else quality(item)

        scored.append((
            resolution,
            bandwidth,
            quality(item),
            item
        ))

    scored.sort(key=lambda x: x[:3], reverse=True)

    return scored[0][3] if scored else None


def main():
    print("Lecture des playlists...")

    base_text = fetch(BASE_URL)
    source_text = fetch(SOURCE_URL)

    header, base_entries = parse(base_text)
    _, source_entries = parse(source_text)

    result = ["#EXTM3U"]
    if header:
        result = [header[0]]

    updated = 0
    ignored = 0

    for entry in base_entries:
        old_url = entry["url"]

        # Ne toucher qu'aux liens utilisant exactement le proxy.
        if not old_url.startswith(PROXY):
            result.extend(entry["meta"])
            result.append(old_url)
            ignored += 1
            continue

        best = find_best(entry, source_entries)

        result.extend(entry["meta"])

        if not best:
            result.append(old_url)
            print("Aucune correspondance :", entry["name"])
            continue

        new_url = best["url"]

        # Évite un double préfixe si la source utilise déjà le proxy.
        if new_url.startswith(PROXY):
            new_url = new_url[len(PROXY):]

        # Encode l'URL complète pour préserver ? et & dans le paramètre.
        final_url = PROXY + quote(new_url, safe="")

        result.append(final_url)

        if final_url != old_url:
            updated += 1
            print("Actualisé :", entry["name"])

    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write("\n".join(result) + "\n")

    print("--------------------------------")
    print("Actualisation terminée")
    print("Liens modifiés :", updated)
    print("Liens ignorés :", ignored)
    print("Fichier créé :", OUTPUT)


if __name__ == "__main__":
    main()
