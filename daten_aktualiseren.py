
import re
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


def playlist_analyséieren(inhalt):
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


def numm_normaliséieren(numm):
    # Klammeren an hiren Inhalt ginn ignoréiert.
    numm = re.sub(r"\([^)]*\)", " ", numm)

    # Qualitaets- an Backup-Bezeechnunge ginn ignoréiert.
    numm = re.sub(
        r"\b(4k|uhd|fhd|hd|sd|1080p|720p|576p|backup)\b",
        " ",
        numm,
        flags=re.IGNORECASE
    )

    # Zuelen ausserhalb vu Klammeren bleiwen erhalen.
    numm = re.sub(r"[^a-zA-Z0-9]+", " ", numm)
    return re.sub(r"\s+", " ", numm).strip().casefold()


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
    # D'URL gëtt bewosst net codéiert.
    # De Proxy-Prefix steet genee eemol virun der URL.
    if url.startswith(PROXY):
        url = url[len(PROXY):]

    return PROXY + url


def kandidat_fannen(quell, referenz):
    land = quell["land"]
    tvg_id = quell["tvg_id"]
    numm = numm_normaliséieren(quell["titel"])

    if not land:
        return None

    # Nëmmen de selwechte Land duerf benotzt ginn.
    land_kandidaten = [
        r for r in referenz
        if r["group"] and
        land_normaliséieren(r["group"]) == land_normaliséieren(land)
    ]

    if not land_kandidaten:
        return None

    # Als éischt gëtt d'tvg-id benotzt.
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
        # Wann et keng passend tvg-id gëtt, gëtt den Numm verglach.
        kandidaten = [
            r for r in land_kandidaten
            if numm_normaliséieren(r["titel"]) == numm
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
    print("Playlist gëtt gelueden...")

    quell_inhalt = datei_lueden(QUELL_DATEI)
    referenz_inhalt = url_lueden(REFERENZ_URL)

    quell = playlist_analyséieren(quell_inhalt)
    referenz = playlist_analyséieren(referenz_inhalt)

    zeilen = quell_inhalt.splitlines()
    aktualiséiert = 0
    behalen = 0

    for kanal in quell:
        url = kanal["url"]

        # Nëmmen URLen mam richtege Proxy-Prefix ginn aktualiséiert.
        if not url.startswith(PROXY):
            behalen += 1
            continue

        nei_url = kandidat_fannen(kanal, referenz)

        if nei_url:
            zeilen[kanal["url_index"]] = proxy_url(nei_url)
            aktualiséiert += 1
            print("Aktualiséiert: " + kanal["titel"])
        else:
            behalen += 1
            print("Kee Match fonnt: " + kanal["titel"])

    datei_schreiwen(ZIEL_DATEI, "\n".join(zeilen) + "\n")

    print("--------------------------------")
    print("Aktualiséiert: " + str(aktualiséiert))
    print("Al URL behalen: " + str(behalen))
    print("Fäerdeg: zwee.m3u gouf gespäichert.")


if __name__ == "__main__":
    try:
        playlist_aktualiseren()
    except Exception as fehler:
        print("Feeler: " + str(fehler))
        raise
