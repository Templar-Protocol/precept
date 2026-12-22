"""Select release assets from source changes, never from rebuilt hashes."""

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Final

ADAPTER: Final = "pool_oracle_adapter"
POLICY: Final = "pool_pause_policy"
ROOT: Final = {"pool", "pool_factory", "backstop", "oracle_tripper", ADAPTER}
ALL: Final = ROOT | {POLICY}


def changed(paths: list[str]) -> set[str]:
    selected = set()
    for path in paths:
        if path == "rust-toolchain.toml" or path.startswith(".cargo/"):
            return ALL
        if path in {"Cargo.lock", "Cargo.toml"}:
            selected.update(ROOT)
        if path == "comet.wasm":
            selected.add("backstop")
        if path.startswith("mocks/moderc3156-iface/"):
            selected.add("pool")
        if path.startswith("smart-account-policies/") and path.endswith(
            (".rs", ".toml", ".lock")
        ):
            selected.add(POLICY)
        directory, _, file = path.partition("/")
        name = directory.replace("-", "_")
        if name in ROOT and (
            file.startswith("src/") or file in {"Cargo.toml", "build.rs"}
        ):
            selected.add(name)
    # contractimport! consumes the built factory and backstop interfaces.
    if "pool_factory" in selected:
        selected.add("backstop")
    if "backstop" in selected:
        selected.add("pool")
    return selected


@dataclass(frozen=True, slots=True)
class Release:
    tag: str
    published: str
    assets: frozenset[str]


def parse(raw: object) -> Release:
    match raw:
        case {
            "tag_name": str(tag),
            "published_at": date,
            "draft": bool(draft),
            "prerelease": bool(pre),
            "assets": list(items),
        }:
            names = frozenset(item["name"] for item in items)
            if all(isinstance(n, str) for n in names) and (
                isinstance(date, str) or date is None
            ):
                return Release(tag, "" if pre or draft else date or "", names)
    raise ValueError("invalid release metadata")


def plan(tag: str, releases: list[Release]) -> set[str]:
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError("expected vMAJOR.MINOR.PATCH")
    for release in releases:
        if release.tag == tag:
            assets = release.assets
            names = {n for n in ALL if n + ".wasm" in assets}
            if not names or assets != {"SHA256SUMS"} | {n + ".wasm" for n in names}:
                raise ValueError("unexpected release assets")
            return names

    published = sorted(
        (r for r in releases if r.published and re.fullmatch(r"v\d+\.\d+\.\d+", r.tag)),
        key=lambda r: r.published,
        reverse=True,
    )
    for release in published:
        base = "refs/tags/" + release.tag
        target = "refs/tags/" + tag
        status = subprocess.run(
            ["git", "merge-base", "--is-ancestor", base, target],
            check=False,
            timeout=30,
        )
        if status.returncode == 1:
            continue
        status.check_returncode()
        print(f"Comparing {base} to {target}", file=sys.stderr)
        paths = subprocess.check_output(
            ["git", "diff", "--no-renames", "--name-only", "-z", base, target, "--"],
            timeout=30,
        )
        return changed(paths.decode(errors="replace").split("\0"))
    return ALL


if __name__ == "__main__":
    selected = plan(sys.argv[1], [parse(r) for r in json.load(sys.stdin)])
    print("blend=" + " ".join(sorted(selected - {ADAPTER})))
    print("adapter=" + str(ADAPTER in selected).lower())
