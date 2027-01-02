"""Opens every link of projectale/sources.json and looks for the part of the page it points to.

    python scripts/check_sources.py            # all of them, a few minutes
    python scripts/check_sources.py react.dev  # only the links with this in them

Run it after a change to the list, and now and then: pages move. A site gets one request at a time.
"""
import http.client
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).parents[1]))
from projectale import sources  # noqa: E402


def load(url: str) -> str:
    """The page, or "" and a line about why not. Sites ask to slow down (429), and some
    connections stop halfway while the next one works, so it tries again."""
    for wait in (0, 0, 0, 5, 5, 20):
        time.sleep(wait)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 link check"})
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            problem = str(error)
            if error.code != 429:
                break
            time.sleep(5)
        except (OSError, http.client.HTTPException) as error:
            problem = str(error)
    print(f"{url}\n    {problem}")
    return ""


def check(links: list[str]) -> int:
    """All links of one site. How many are wrong."""
    wrong, pages, start = 0, {}, time.monotonic()
    for link in links:
        url, _, part = link.partition("#")
        if url not in pages:
            pages[url] = load(url)
            time.sleep(0.2)
        # GitHub adds a prefix to the headings of a README, and lists those of a long one in JSON.
        found = re.search(rf"""(?:(?:id|name)=["']?(?:user-content-)?|"anchor":")"""
                          rf"""{re.escape(part)}["'\s>]""",
                          pages[url], re.I)
        if pages[url] and part and not found:
            print(f"{link}\n    no such part on the page")
        wrong += not pages[url] or bool(part and not found)
    print(f"{urlsplit(links[0]).netloc}: {len(links)} links, {wrong} wrong,"
          f" {time.monotonic() - start:.0f} s", flush=True)
    return wrong


if __name__ == "__main__":
    wanted = "".join(sys.argv[1:2])
    every = sorted({link for topic in sources.topics().values() for link in topic.links
                    if wanted in link})
    sites: dict[str, list[str]] = {}
    for link in every:
        sites.setdefault(urlsplit(link).netloc, []).append(link)
    with ThreadPoolExecutor(len(sites) or 1) as pool:
        bad = sum(pool.map(check, sites.values()))
    print(f"{len(every)} links, {bad} wrong")
    sys.exit(bool(bad))
