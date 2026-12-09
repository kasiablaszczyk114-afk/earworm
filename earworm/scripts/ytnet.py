"""Reach YouTube from behind a VPN or network filter.

Many VPNs answer YouTube's name with a fake local address (e.g. 198.18.x.x), so the connection dies. When that happens
we ask a public DNS-over-HTTPS service for YouTube's real address and connect there instead; the encrypted connection
still checks YouTube's own certificate, so this is as safe as a normal connection. Only YouTube hosts are affected.
"""
import ipaddress
import json
import socket
import urllib.request

YT_SUFFIXES = ("youtube.com", "youtu.be", "googlevideo.com", "ytimg.com", "youtube-nocookie.com", "youtubei.googleapis.com")
DOH = ("https://8.8.8.8/resolve?name={}&type=A", "https://1.1.1.1/dns-query?name={}&type=A")
SHARED = ipaddress.ip_network("100.64.0.0/10")

_system = socket.getaddrinfo
_cache = {}
_forced = False


def _is_youtube(host) -> bool:
    host = (host.decode() if isinstance(host, bytes) else str(host or "")).lower().rstrip(".")
    return any(host == s or host.endswith("." + s) for s in YT_SUFFIXES)


def _fake(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    return ip.is_private or ip.is_reserved or ip.is_loopback or ip.is_unspecified or ip.is_link_local or ip in SHARED


def _doh(host: str) -> list:
    if host in _cache:
        return _cache[host]
    for url in DOH:
        try:
            request = urllib.request.Request(url.format(host), headers={"Accept": "application/dns-json"})
            with urllib.request.urlopen(request, timeout=8) as response:
                answers = json.loads(response.read().decode()).get("Answer", [])
            found = [a["data"] for a in answers if a.get("type") == 1 and not _fake(a["data"])]
            if found:
                _cache[host] = found
                return found
        except Exception:
            continue
    return []


def _getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if not _is_youtube(host) or family == socket.AF_INET6:
        return _system(host, port, family, type, proto, flags)
    name = host.decode() if isinstance(host, bytes) else host
    system = None
    if not _forced:
        try:
            system = _system(host, port, family, type, proto, flags)
            if not all(_fake(entry[4][0]) for entry in system):
                return system
        except OSError:
            pass
    real = _doh(name)
    if not real:
        if system is not None:
            return system
        return _system(host, port, family, type, proto, flags)
    kinds = [type] if type else [socket.SOCK_STREAM]
    return [(socket.AF_INET, k, proto or socket.IPPROTO_TCP, "", (ip, _port(port))) for ip in real for k in kinds]


def _port(port) -> int:
    if isinstance(port, int):
        return port
    port = str(port or 0)
    return int(port) if port.isdigit() else socket.getservbyname(port)


def install() -> None:
    socket.getaddrinfo = _getaddrinfo


def force() -> None:
    """After a failed connection, use the public DNS answer for YouTube even if the local one looked real."""
    global _forced
    _forced = True


BROWSER = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Accept-Language": "en-US,en;q=0.9",
    "Cookie": "CONSENT=PENDING+987; SOCS=CAI",
}


def embed_ok(video_id: str):
    """Will the video play inside the game? True / False / None (could not tell).
    The watch page says whether it plays at all here (age limit, blocked country, private) and whether its owner
    allows playing it on other sites; oEmbed is the fallback when that page cannot be read."""
    import re
    import urllib.error
    import urllib.parse
    try:
        request = urllib.request.Request("https://www.youtube.com/watch?v=" + urllib.parse.quote(video_id), headers=BROWSER)
        with urllib.request.urlopen(request, timeout=15) as response:
            page = response.read().decode("utf-8", "replace")
        status = re.search(r'"playabilityStatus":\{"status":"(\w+)"', page)
        embed = re.search(r'"playableInEmbed":(true|false)', page)
        # "Sign in to confirm you're not a bot" (common on a VPN) says nothing about the video: ask oEmbed instead
        bot_check = status and status.group(1) == "LOGIN_REQUIRED" and "not a bot" in page[status.start():status.start() + 400]
        if status and status.group(1) != "OK" and not bot_check:
            return False
        if embed and not bot_check:
            return embed.group(1) == "true"
    except Exception:
        pass
    try:
        url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + video_id)
        with urllib.request.urlopen(url, timeout=10):
            return True
    except urllib.error.HTTPError as error:
        return False if error.code in (401, 403, 404) else None
    except Exception:
        return None
