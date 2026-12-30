"""Publish only the immutable Quran data edition after exact GitHub asset verification."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from quran_text import REPO, TAG, URL, require, sha

BASE = f"https://api.github.com/repos/{REPO}"
UPLOAD_BASE = f"https://uploads.github.com/repos/{REPO}/releases/"
MARKER = f"Managed by tools/quran_release.py; edition {TAG}."


def api(method, url, payload=None, ctype="application/json"):
    require(url.startswith(BASE + "/") or url.startswith(UPLOAD_BASE), "unexpected API destination")
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"],
               "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "Content-Type": ctype, "User-Agent": "Persie0-quran-release"}
    if payload is not None and not isinstance(payload, bytes):
        payload = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=payload, headers=headers, method=method)
    # Never blindly retry uploads or draft creation: reconcile on a later invocation.
    for attempt in range(7):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            if method == "POST" or error.code not in (403, 429, 500, 502, 503, 504):
                raise
            delay = error.headers.get("Retry-After")
            delay = max(1, int(delay)) if delay and delay.isdigit() else min(60, 2 ** (attempt + 1))
            print("GitHub API response", error.code, "retry in", delay, "seconds", flush=True)
            time.sleep(delay)
    raise RuntimeError("GitHub API retry limit exceeded")


def pages(url):
    result = []
    for page in range(1, 100):
        batch = api("GET", url + ("&" if "?" in url else "?") + f"per_page=100&page={page}")
        require(isinstance(batch, list), "unexpected GitHub collection")
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise RuntimeError("unexpectedly large collection")


def asset_matches(asset, record):
    return (asset.get("state") == "uploaded" and asset.get("name") == record["name"]
            and asset.get("size") == record["bytes"]
            and asset.get("digest") == "sha256:" + record["sha256"])


def asset_inventory(release):
    require(isinstance(release.get("id"), int), "invalid release ID")
    entries = pages(BASE + f"/releases/{release['id']}/assets")
    assets = {x["name"]: x for x in entries}
    require(len(assets) == len(entries), "duplicate remote asset names")
    return assets


def check_inventory(assets, records, complete):
    expected = {r["name"]: r for r in records}
    require(len(expected) == len(records), "duplicate local asset names")
    require(set(assets) <= set(expected), "unrelated preexisting release assets")
    if complete:
        require(set(assets) == set(expected)
                and all(asset_matches(assets[n], rec) for n, rec in expected.items()),
                "remote release inventory differs from exact local assets")


def draft(spec):
    found = [r for r in pages(BASE + "/releases") if r.get("tag_name") == TAG]
    require(len(found) <= 1, "duplicate release tag")
    if found:
        require(MARKER in (found[0].get("body") or ""), "unrelated release")
        return found[0]
    # The source notice is embedded verbatim in every text asset and the manifest.
    return api("POST", BASE + "/releases", {
        "tag_name": TAG, "target_commitish": os.environ["GITHUB_SHA"],
        "name": "Quran — Tanzil Uthmani 1.1 (Arabic text v1)",
        "body": ("Verbatim Tanzil Project Arabic text, Uthmani Medina Mushaf (Hafs). "
                 "114 surahs and 6,236 numbered ayahs. Source Bismillah convention preserved. "
                 "Creative Commons Attribution 3.0, verbatim redistribution only under Tanzil terms. "
                 f"Source: {spec['sourceLink']}\nLicense: {spec['licenseUrl']}\n"
                 "Attribution and exact original copyright block embedded in every JSON file. "
                 "No translation, recorded recitation or timings.\n\n" + MARKER),
        "draft": True, "prerelease": False})


def upload_all(release, work, records):
    assets = asset_inventory(release)
    check_inventory(assets, records, complete=False)
    upload_base = release.get("upload_url", "").split("{")[0]
    require(upload_base == UPLOAD_BASE + str(release["id"]) + "/assets", "unexpected upload URL")
    for record in records:
        name = record["name"]
        current = assets.get(name)
        if current and asset_matches(current, record):
            continue
        require(release["draft"], "published release differs; refusing mutation")
        if current:
            require(current.get("state") == "starter" and current.get("size") == 0,
                    "preexisting asset differs: " + name)
            api("DELETE", BASE + f"/releases/assets/{current['id']}")
        path = work / name
        contents = path.read_bytes()
        require(len(contents) == record["bytes"] and sha(contents) == record["sha256"],
                "local asset changed: " + name)
        url = upload_base + "?" + urllib.parse.urlencode({"name": name})
        uploaded = api("POST", url, contents)
        require(asset_matches(uploaded, record), "uploaded asset digest/length differs: " + name)
        print("Verified upload", name, flush=True)
        time.sleep(1.5)
    check_inventory(asset_inventory(release), records, complete=True)


def publish(spec, work, records):
    require(os.environ.get("GITHUB_REPOSITORY") == REPO, "wrong target repository")
    require(os.environ.get("GITHUB_REF") == "refs/heads/main", "publication only from main")
    require(len(records) == 115, "unexpected Quran asset count")
    release = draft(spec)
    upload_all(release, work, records)
    if release["draft"]:
        result = api("PATCH", BASE + f"/releases/{release['id']}",
                     {"draft": False, "make_latest": "false"})
        require(result.get("draft") is False and result.get("tag_name") == TAG,
                "release publication not confirmed")
    print("Verified public release manifest:", URL + "chapters.json", flush=True)
