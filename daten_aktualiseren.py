
import re
import unicodedata
import urllib.request
from urllib.parse import urljoin

QUELL_DATEI = "een.m3u"
ZIEL_DATEI = "zwee.m3u"
REFERENZ_URL = "https://raw.githubusercontent.com/leanhhu061206/LIVETV/refs/heads/main/world.m3u"
PROXY = "https://letzmy.dpdns.org/manifest.m3u8?url="
PROXY_ALT = "https://letzmy.dpdns.org/manifest.m3u8?url="
ZEIT_LIMIT = 15


def url_lueden(url):
    anfro = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(anfro, timeout=ZEIT_LIMIT) as antwort:
        return antwort.read().decode("utf-8", errors="replace")


def datei_lueden(datei):
    with open(datei, "r", encoding="utf-8-sig") as f:
        return f.read()


def datei_schreiwen(datei, inhalt):
    with open(datei, "w", encoding="utf-8", newline="\n") as f:
        f.write(inhalt)


def attribut_liesen(zeil, attribut):
    muster = r'(?:^|\s)' + re.escape(attribut) + r'="([^"]*)"'
    treffer = re.search(muster, zeil, re.IGNORECASE)
    return treffer.group(1).strip() if treffer else ""


def playlist_analysieren(inhalt):
    zeilen = inhalt.splitlines()
    resultater = []

    i = 0
    while i < len(zeilen):
        if zeilen[i].startswith("#EXTINF:"):
            extinf = zeilen[i]
            url_index = None

            for j in range(i + 1, len(zeilen)):
                if zeilen[j].strip() and not zeilen[j].startswith("#"):
                    url_index = j
                    break

            if url_index is not None:
                titel = extinf.split(",", 1)[-1].strip()

                resultater.append({
                    "extinf": extinf,
                    "titel": titel,
                    "tvg_id": attribut_liesen(extinf, "tvg-id"),
                    "land": attribut_liesen(extinf, "country"),
                    "group": attribut_liesen(extinf, "group-title"),
                    "url": zeilen[url_index].strip(),
                    "url_index": url_index
                })

        i += 1

    return resultater


def land_normalisieren(land):
    return re.sub(r"\s+", " ", land.strip()).casefold()


NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90
}

CYRILLIC_TO_LATIN = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
    "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i",
    "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "",
    "э": "e", "ю": "yu", "я": "ya"
})


def nombre_mots_vers_chiffres(tokens):
    resultat = []
    i = 0

    while i < len(tokens):
        mot = tokens[i]
        valeur = NUMBER_WORDS.get(mot)

        if valeur is None:
            resultat.append(mot)
            i += 1
            continue

        # Combine forms such as "twenty one" into "21".
        if valeur >= 20 and i + 1 < len(tokens):
            unite = NUMBER_WORDS.get(tokens[i + 1])
            if unite is not None and 1 <= unite <= 9:
                valeur += unite
                i += 1

        resultat.append(str(valeur))
        i += 1

    return resultat


def numm_normalisieren(numm, land=""):
    # Text in parentheses, quality labels and backup labels are ignored.
    numm = re.sub(r"\([^)]*\)", " ", numm)
    numm = re.sub(
        r"\b(4k|uhd|fhd|hd|sd|1080p|720p|576p|backup)\b",
        " ",
        numm,
        flags=re.IGNORECASE
    )

    # Remove accents and normalize case for every country.
    numm = unicodedata.normalize("NFKD", numm)
    numm = "".join(c for c in numm if not unicodedata.combining(c))
    numm = numm.casefold()

    # Transliterate Cyrillic even when the country field is missing.
    numm = numm.translate(CYRILLIC_TO_LATIN)

    # Keep letters and digits after transliteration.
    numm = re.sub(r"[^a-z0-9]+", " ", numm)
    tokens = re.sub(r"\s+", " ", numm).strip().split()
    tokens = nombre_mots_vers_chiffres(tokens)
    numm = " ".join(tokens)

    # Known spelling variants.
    compact = numm.replace(" ", "")
    if compact == "cmtv":
        return "cmtv"

    return numm


def qualitaet_bezeechnung(numm):
    n = numm.upper()

    if "4K" in n or "UHD" in n:
        return 4
    if "FHD" in n or "1080" in n:
        return 3
    if "HD" in n or "720" in n:
        return 2
    return 1


def hls_varianten_lueden(url):
    try:
        inhalt = url_lueden(url)
    except Exception:
        return None

    if "#EXT-X-STREAM-INF" not in inhalt:
        return None

    zeilen = inhalt.splitlines()
    varianten = []
    aktuell = 0

    for i, zeil in enumerate(zeilen):
        if zeil.startswith("#EXT-X-STREAM-INF:"):
            res = re.search(r"RESOLUTION=\d+x(\d+)", zeil)
            band = re.search(r"BANDWIDTH=(\d+)", zeil)

            haicht = int(res.group(1)) if res else 0
            bandwidth = int(band.group(1)) if band else 0

            if haicht >= 2160:
                aktuell = 4
            elif haicht >= 1080:
                aktuell = 3
            elif haicht >= 720:
                aktuell = 2
            else:
                aktuell = 1

            for j in range(i + 1, len(zeilen)):
                if zeilen[j].strip() and not zeilen[j].startswith("#"):
                    varianten.append({
                        "url": urljoin(url, zeilen[j].strip()),
                        "qualitaet": aktuell,
                        "bandwidth": bandwidth
                    })
                    break

    if not varianten:
        return None

    varianten.sort(
        key=lambda x: (x["qualitaet"], x["bandwidth"]),
        reverse=True
    )

    return varianten[0]


def beschte_stream_quell(url):
    variant = hls_varianten_lueden(url)

    if variant:
        return variant["url"], variant["qualitaet"]

    return url, 1


def proxy_url(url):
    # D'URL gett bewosst net codeiert.
    # De Proxy-Prefix steet genee eemol virun der URL.
    if url.startswith(PROXY):
        url = url[len(PROXY):]

    return PROXY + url


def kandidat_fannen(quell, referenz):
    land = quell["land"]
    tvg_id = quell["tvg_id"]
    numm = numm_normalisieren(quell["titel"], land)

    # If the source country is known, restrict matching to that country.
    # If it is missing, search every entry in the reference playlist.
    if land:
        land_kandidaten = [
            r for r in referenz
            if r["group"] and
            land_normalisieren(r["group"]) == land_normalisieren(land)
        ]
    else:
        land_kandidaten = referenz

    if not land_kandidaten:
        return None

    # Als eischt gett d'tvg-id benotzt.
    if tvg_id:
        id_kandidaten = [
            r for r in land_kandidaten
            if r["tvg_id"] and
            r["tvg_id"].casefold() == tvg_id.casefold()
        ]
    else:
        id_kandidaten = []

    if id_kandidaten:
        kandidaten = id_kandidaten
    else:
        # Wann et keng passend tvg-id gett, gett den Numm verglach.
        kandidaten = [
            r for r in land_kandidaten
            if numm_normalisieren(r["titel"], land) == numm
        ]

    if not kandidaten:
        return None

    beschte = None
    beschte_score = (-1, -1)

    for kandidat in kandidaten:
        stream_url, hls_qualitaet = beschte_stream_quell(
            kandidat["url"]
        )

        titel_qualitaet = qualitaet_bezeechnung(
            kandidat["titel"]
        )

        qualitaet = max(hls_qualitaet, titel_qualitaet)
        score = (qualitaet, titel_qualitaet)

        if score > beschte_score:
            beschte_score = score
            beschte = stream_url

    return beschte


def playlist_aktualiseren():
    print("Playlist gett gelueden...")

    quell_inhalt = datei_lueden(QUELL_DATEI)
    referenz_inhalt = url_lueden(REFERENZ_URL)

    quell = playlist_analysieren(quell_inhalt)
    referenz = playlist_analysieren(referenz_inhalt)

    zeilen = quell_inhalt.splitlines()
    aktualisiert = 0
    behalen = 0

    for kanal in quell:
        url = kanal["url"]

        # Nemmen URLen mam richtege Proxy-Prefix ginn aktualisiert.
        if not url.startswith(PROXY):
            behalen += 1
            continue

        nei_url = kandidat_fannen(kanal, referenz)

        if nei_url:
            zeilen[kanal["url_index"]] = proxy_url(nei_url)
            aktualisiert += 1
            print("Aktualiseiert: " + kanal["titel"])
        else:
            behalen += 1
            print("Kee Match fonnt: " + kanal["titel"])

    datei_schreiwen(ZIEL_DATEI, "\n".join(zeilen) + "\n")

    print("--------------------------------")
    print("Aktualiseiert: " + str(aktualisiert))
    print("Al URL behalen: " + str(behalen))
    print("Faerdeg: zwee.m3u gouf gespaichert.")


if __name__ == "__main__":
    try:
        playlist_aktualiseren()
    except Exception as fehler:
        print("Feeler: " + str(fehler))
        raise
