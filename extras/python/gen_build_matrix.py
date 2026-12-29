#!/usr/bin/env python3
"""
Single source of truth for "which board is which" (BOARD_INFO/BOARD_ALIASES,
see iotsa-board-traits.ini/#222) and for "which examples/tests/sandbox entries build
with which board/flags" (every examples/*/iotsa-build.json, tests/*/iotsa-build.json,
and sandbox/*/iotsa-build.json). Turns these into:
  - the layer-1/layer-2 board.ini sections (--format=board-defs-ini)
  - the toplevel platformio.ini env list (--format=platformio-ini)
  - a GitHub Actions matrix, per CI backend (--format=github-matrix --backend=...)
  - a standalone platformio.ini for a single entry (--format=standalone-ini --dir=...)

See docs/module-interface-status.md and the #156/#222 discussions for background.
"""
import argparse
import datetime
import io
import json
import os
import sys

REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))

# Layer 3 processor/USB-wiring traits (see iotsa-board-traits.ini and #222) -> the
# build_flags that trait contributes. iotsa-board-traits.ini is hand-authored (rare
# changes, real pio-specific lib_deps/lib_ignore syntax not worth generalizing
# here) so this is the one place its *build_flags* are duplicated in Python --
# needed because emit_github_matrix/emit_standalone_ini don't go through any
# ini extends chain, so they can't pick a trait's flags up by inheritance the
# way a local `pio run` build does. Keep in sync with iotsa-board-traits.ini by hand.
# See iotsa-board-traits.ini [_esp32_allvariants] and #127.
_NIMBLE_STACK = "-DCONFIG_BT_NIMBLE_HOST_TASK_STACK_SIZE=8192"
_HTTPS_LOGLEVEL = "-DHTTPS_LOGLEVEL=2"   # see iotsa-board-traits.ini [_esp32_allvariants] and #182
TRAIT_BUILD_FLAGS = {
    "_esp8266": [],
    "_esp32_allvariants": [_NIMBLE_STACK, _HTTPS_LOGLEVEL],
    "_esp32c3_extusb": [_NIMBLE_STACK, _HTTPS_LOGLEVEL, "-DESP32C3"],
    "_esp32c3_nativeusb": [_NIMBLE_STACK, _HTTPS_LOGLEVEL, "-DESP32C3", "-DARDUINO_USB_MODE=1", "-DARDUINO_USB_CDC_ON_BOOT=1",
                            "-DIOTSA_SERIAL_SPEED=460800", "-DIOTSA_DELAY_ON_BOOT=3"],
    "_esp32s3_nativeusb": [_NIMBLE_STACK, _HTTPS_LOGLEVEL, "-DESP32S3", "-DARDUINO_USB_MODE=1", "-DARDUINO_USB_CDC_ON_BOOT=1",
                            "-DIOTSA_SERIAL_SPEED=460800", "-DIOTSA_DELAY_ON_BOOT=3"],
    "_esp32c6_nativeusb": [_NIMBLE_STACK, _HTTPS_LOGLEVEL, "-DESP32C6", "-DARDUINO_USB_MODE=1", "-DARDUINO_USB_CDC_ON_BOOT=1",
                            "-DIOTSA_SERIAL_SPEED=460800", "-DIOTSA_DELAY_ON_BOOT=3"],
}

# Per chip family, the pinned PlatformIO platform, for emit_standalone_ini (no
# ini extends chain to the traits there either). Keep in sync with
# iotsa-board-traits.ini's [_esp8266] / [_esp32_allvariants] by hand (#269).
FAMILY_PLATFORM = {
    "esp8266": "espressif8266@4.0",
    "esp32": "espressif32@9.0.0",
}

# Layer 2 (boards we use) and layer 1 (vanilla_* role aliases) are authored in
# the toplevel iotsa-board.json -- the single source of truth. Each board entry
# also carries human-facing fields (display_name, description, chip, reference,
# provenance, best_example, constraints, status, notes) consumed only by
# emit_boards_md() -> docs/boards.md; the build emitters ignore them. See #224.
#
# Per board, the build-facing keys: pio_board (the real PlatformIO board ID),
# fqbn (arduino-cli, or null), trait (layer 3, see TRAIT_BUILD_FLAGS above and
# iotsa-board-traits.ini), family (drives emit_standalone_ini's "platform =" via FAMILY_PLATFORM
# line), and the hardware facts not covered by the trait -- build_flags (e.g. a
# neopixel pin), partitions / mcu / flash_size. build_flags here is
# *board-specific only*: emit_board_defs_ini pulls the trait's flags in via ini
# extends/interpolation, while emit_github_matrix / emit_standalone_ini (no ini
# inheritance) combine TRAIT_BUILD_FLAGS[trait] + this board's own themselves.
_BOARD_JSON = os.path.join(REPO_ROOT, "iotsa-board.json")
with open(_BOARD_JSON) as _f:
    _board_data = json.load(_f)
BOARD_INFO = _board_data["boards"]

# Layer 1 role aliases: pure synonyms for "whichever layer-2 board is our
# current default for this chip family". Resolved once, right after an
# iotsa-build.json variant is read, so every emitter below only ever sees a
# real BOARD_INFO key. ALIAS_INFO keeps the per-alias description for
# emit_boards_md(); BOARD_ALIASES is the bare name->target map everything else
# uses.
ALIAS_INFO = _board_data["aliases"]
BOARD_ALIASES = {name: a["target"] for name, a in ALIAS_INFO.items()}


def resolved_build_flags(board, extra_flags=()):
    """Full build_flags for `board`: its trait's flags, then its own, then
    `extra_flags` (typically a variant's own list). Used by emitters that
    have no ini extends chain to inherit the trait's flags through
    (emit_github_matrix, emit_standalone_ini) -- emit_platformio_ini instead
    lets `${board.build_flags}` interpolation pick them up via inheritance."""
    info = BOARD_INFO[board]
    return list(TRAIT_BUILD_FLAGS.get(info["trait"], [])) + list(info["build_flags"]) + list(extra_flags)


def merge_patch(default, override):
    """RFC 7396 JSON Merge Patch: override replaces default per top-level key;
    a null value in override deletes that key."""
    result = dict(default or {})
    for k, v in (override or {}).items():
        if v is None:
            result.pop(k, None)
        else:
            result[k] = v
    return result


def load_entries():
    """Returns a list of dicts, one per (directory, variant), fully merged.

    Order matters here beyond readability: this is also the order jobs land in
    the generated GitHub Actions matrix, and GitHub schedules matrix jobs
    roughly front-to-back against the runner pool. tests/ (KitchenSink and
    friends -- broad, deliberately-stressed coverage) goes first so a basic,
    widespread breakage surfaces as an early red job instead of waiting behind
    the much longer examples/ tail; sandbox/ (still churning, #222) next;
    examples/ (doc-grade, most numerous, least likely to catch something novel)
    last.
    """
    entries = []
    for kind, base in (("test", "tests"), ("sandbox", "sandbox"), ("example", "examples")):
        base_dir = os.path.join(REPO_ROOT, base)
        if not os.path.isdir(base_dir):
            continue
        for name in sorted(os.listdir(base_dir)):
            build_json = os.path.join(base_dir, name, "iotsa-build.json")
            if not os.path.isfile(build_json):
                continue
            with open(build_json) as f:
                spec = json.load(f)
            source = spec.get("source", f"{base}/{name}")
            defaults = spec.get("defaults", {})
            for variant in spec["variants"]:
                merged = merge_patch(defaults, variant)
                if merged.get("board") in BOARD_ALIASES:
                    merged["board"] = BOARD_ALIASES[merged["board"]]
                merged["kind"] = kind
                merged["name"] = name
                merged["source"] = source
                # tests/ exists specifically to hold minimal-complete-coverage variants
                # (see #216) -- every test entry counts by default. sandbox/ (#222)
                # defaults the same way: it's under active development, so it wants
                # fast feedback on every develop push, not just full-tier runs. An
                # example only counts if it says so explicitly (it covers a
                # module/combination no test/sandbox entry does either).
                merged.setdefault("minimal", kind in ("test", "sandbox"))
                merged.setdefault("ci", {"platformio": True, "arduino": False})
                merged.setdefault("build_flags", [])
                merged.setdefault("lib_deps", [])
                entries.append(merged)
    return entries


def env_name(e):
    # name-kind-label-board: name+kind+label together fully identify *what* is
    # being built (the program, which category, which flavor of it); board is
    # the one axis that's purely "which target to compile that same identity
    # for", so it trails as a qualifier -- same program+kind+label's board
    # variants then sort next to each other, sharing everything but the last
    # segment. See #222.
    parts = [e["name"], e["kind"]]
    if e.get("label"):
        parts.append(e["label"])
    parts.append(e["board"])
    return "-".join(parts)


def emit_board_defs_ini(out):
    """Layer 1 (vanilla_* aliases) and layer 2 (boards we use) sections,
    extending the hand-authored layer-3 traits in iotsa-board-traits.ini. See
    platformio.ini's extra_configs and #222."""
    out.write(f"; Generated {datetime.date.today().isoformat()} by "
              "extras/python/gen_build_matrix.py from iotsa-board.json --\n")
    out.write("; do not hand-edit, regenerate instead:\n")
    out.write(";   python3 extras/python/gen_build_matrix.py --format=board-defs-ini -o iotsa-board-defs.ini\n")
    out.write(";\n")
    out.write("; Vendored into an app repo? The date above is this copy's vintage -- once in\n")
    out.write("; a while, diff -c it against the current iotsa iotsa-board-defs.ini for\n")
    out.write("; relevant changes. Never edit a board section here downstream: put\n")
    out.write("; app-specific board choices in the app's own platformio.ini. A section here\n")
    out.write("; that isn't in iotsa's copy is the signal it still needs porting back.\n")
    out.write(";\n; Layer 2 -- boards we actually use. See iotsa-board-traits.ini for layer 3.\n\n")
    for board, info in BOARD_INFO.items():
        out.write(f"[{board}]\n")
        out.write(f"extends = {info['trait']}\n")
        out.write(f"board = {info['pio_board']}\n")
        if info.get("mcu"):
            out.write(f"board_build.mcu = {info['mcu']}\n")
        if info.get("partitions"):
            out.write(f"board_build.partitions = {info['partitions']}\n")
        if info.get("flash_size"):
            out.write(f"board_upload.flash_size = {info['flash_size']}\n")
        if info["build_flags"]:
            # ${trait.build_flags}, not a bare list: a plain `build_flags = ...`
            # here would *replace* the inherited trait value instead of adding
            # to it -- PlatformIO's extends does not auto-concatenate.
            out.write(f"build_flags = ${{{info['trait']}.build_flags}} {' '.join(info['build_flags'])}\n")
        out.write("\n")
    out.write("; Layer 1 -- vanilla_* role aliases, pure synonyms.\n\n")
    for alias, target in BOARD_ALIASES.items():
        out.write(f"[{alias}]\n")
        out.write(f"extends = {target}\n\n")


def _md_ref(ref):
    """Render a board's `reference` value: a URL -> a link; anything else
    (a repo-relative path, owner/repo:path) -> inline code; None -> em dash."""
    if not ref:
        return "—"
    if ref.startswith(("http://", "https://")):
        return f"[{ref}]({ref})"
    return f"`{ref}`"


def emit_boards_md(out):
    """docs/boards.md -- the human-readable board reference, generated from the
    same iotsa-board.json the build sections come from. Build-facing fields
    (pio_board/fqbn/trait/partitions/...) plus the authored human fields
    (display_name/description/chip/reference/provenance/best_example/
    constraints/status/notes). See #224."""
    out.write("<!-- Generated by extras/python/gen_build_matrix.py from iotsa-board.json --\n")
    out.write("     do not hand-edit, regenerate instead:\n")
    out.write("       python3 extras/python/gen_build_matrix.py --format=boards-md -o docs/boards.md\n")
    out.write("-->\n")
    out.write("# iotsa board reference\n\n")
    out.write("Every board iotsa knows about, generated from the single source of truth\n")
    out.write("[`iotsa-board.json`](../iotsa-board.json). The build sections in\n")
    out.write("`iotsa-board-defs.ini` (and each example's `platformio.ini`) come from the same\n")
    out.write("file. Processor/USB-wiring *traits* are one layer down, hand-authored in\n")
    out.write("[`iotsa-board-traits.ini`](../iotsa-board-traits.ini).\n\n")

    out.write("## At a glance\n\n")
    out.write("| Board | Chip | Status | What it is |\n")
    out.write("|---|---|---|---|\n")
    for name, info in BOARD_INFO.items():
        out.write(f"| [`{name}`](#{name}) | {info['chip']} | {info['status']} | {info['description']} |\n")
    out.write("\n")

    out.write("## Boards\n\n")
    for name, info in BOARD_INFO.items():
        out.write(f"### <a id=\"{name}\"></a>`{name}` — {info['display_name']}\n\n")
        out.write(f"{info['description']}\n\n")
        out.write(f"- **Chip:** {info['chip']}\n")
        out.write(f"- **Status:** {info['status']}\n")
        fqbn = info['fqbn'] or "—"
        out.write(f"- **PlatformIO board:** `{info['pio_board']}` · **Arduino FQBN:** `{fqbn}`\n")
        extras = []
        if info.get("partitions"):
            extras.append(f"partitions `{info['partitions']}`")
        if info.get("flash_size"):
            extras.append(f"flash {info['flash_size']}")
        if info["build_flags"]:
            extras.append(f"build flags `{' '.join(info['build_flags'])}`")
        if extras:
            out.write(f"- **Build:** {', '.join(extras)}\n")
        out.write(f"- **Provenance:** {info['provenance']}\n")
        if info.get("constraints"):
            out.write(f"- **Constraints:** {info['constraints']}\n")
        out.write(f"- **Reference:** {_md_ref(info['reference'])}\n")
        out.write(f"- **Example:** {info['best_example'] or '—'}\n")
        if info.get("notes"):
            out.write(f"- **Notes:** {info['notes']}\n")
        out.write("\n")

    out.write("## Role aliases\n\n")
    out.write("Build targets that mean \"whichever real board is iotsa's current default for\n")
    out.write("this chip family\" -- examples and tests target these, not a concrete board.\n\n")
    out.write("| Alias | Currently | Meaning |\n")
    out.write("|---|---|---|\n")
    for alias, ai in ALIAS_INFO.items():
        out.write(f"| `{alias}` | [`{ai['target']}`](#{ai['target']}) | {ai['description']} |\n")
    out.write("\n")


def emit_platformio_ini(entries, out):
    out.write("; Generated by extras/python/gen_build_matrix.py from examples/*/iotsa-build.json,\n")
    out.write("; tests/*/iotsa-build.json, and sandbox/*/iotsa-build.json -- do not hand-edit,\n")
    out.write("; regenerate instead:\n")
    out.write(";   python3 extras/python/gen_build_matrix.py --format=platformio-ini -o generated_envs.ini\n\n")
    skips = []
    for e in entries:
        if not e["ci"].get("platformio", True):
            continue
        board = e["board"]
        info = BOARD_INFO.get(board)
        if info is None:
            print(f"warning: unknown board {board!r}, skipping env for {env_name(e)}",
                  file=sys.stderr)
            continue
        out.write(f"[env:{env_name(e)}]\n")
        out.write(f"extends = {board}\n")
        # Exclude the source's own .pio/: a standalone build of the example
        # (its own platformio.ini) leaves one there, and its libdeps' example
        # sketches would otherwise get compiled into this env and fail.
        out.write(f"build_src_filter = +<*> +<../{e['source']}> -<../{e['source']}/.pio/>\n")
        if e["build_flags"]:
            out.write(f"build_flags = ${{{board}.build_flags}} {' '.join(e['build_flags'])}\n")
        if e.get("partitions"):
            out.write(f"board_build.partitions = {e['partitions']}\n")
        if e["lib_deps"]:
            out.write(f"lib_deps = \n")
            out.write(f"    ${{{board}.lib_deps}}\n")
            for dep in e["lib_deps"]:
                out.write(f"    {dep}\n")
        out.write("\n")
        skip_reason = (e.get("skip") or {}).get("platformio")
        if skip_reason:
            skips.append((env_name(e), "platformio", skip_reason))
    for name, backend, reason in skips:
        print(f"note: {name} generated for local dev, but CI skips it "
              f"({backend}): {reason}", file=sys.stderr)


def emit_github_matrix(entries, backend, tier, out):
    matrix = []
    skips = []
    for e in entries:
        if not e["ci"].get(backend, False):
            continue
        if tier == "minimal" and not e["minimal"]:
            continue
        skip_reason = (e.get("skip") or {}).get(backend)
        if skip_reason:
            skips.append((env_name(e), skip_reason))
            continue
        board = e["board"]
        info = BOARD_INFO.get(board)
        if info is None:
            print(f"warning: unknown board {board!r}, skipping {env_name(e)}",
                  file=sys.stderr)
            continue
        # pio ci (platformio backend) and arduino-cli both build outside any ini
        # extends chain, so unlike a local `pio run` they can't pick up a
        # board's/trait's facts by inheritance -- resolve them explicitly here.
        # A variant's own "partitions" wins if set, else the board's default.
        partitions = e.get("partitions") or info.get("partitions") or ""
        item = {
            "name": env_name(e),
            "kind": e["kind"],
            "example": e["name"],
            "source": e["source"],
            "board": board,
            "build_flags": " ".join(resolved_build_flags(board, e["build_flags"])),
            # newline-joined, not a JSON list: GitHub Actions matrix values are consumed
            # as plain strings in the job's env block, so lists are awkward there. A
            # newline-joined string plugs directly into a multi-line platformio
            # --project-option="lib_deps=..." value, the same list syntax platformio.ini
            # itself uses.
            "extra_lib_deps": "\n".join(e["lib_deps"]),
            "partitions": partitions,
        }
        if backend == "platformio":
            item["pio_board"] = info["pio_board"]
        elif backend == "arduino":
            if not info["fqbn"]:
                print(f"warning: board {board!r} has no arduino-cli FQBN, "
                      f"skipping {env_name(e)}", file=sys.stderr)
                continue
            item["fqbn"] = info["fqbn"]
            if partitions == "min_spiffs.csv":
                item["partition_scheme"] = "min_spiffs"
        matrix.append(item)
    for name, reason in skips:
        print(f"note: skipping {name} for {backend}: {reason}", file=sys.stderr)
    # Compact, single-line: this is meant to be captured directly into a
    # $GITHUB_OUTPUT value, where a multi-line value needs extra heredoc ceremony.
    json.dump({"include": matrix}, out, separators=(",", ":"))
    out.write("\n")


def iotsa_lib_deps(target_dir):
    """Where should this standalone example's iotsa dependency come from?

    <target_dir>/iotsa-config.json can set a toplevel "iotsa" field to an
    explicit lib_deps-style value (a git URL#ref, to pin against a specific
    published branch/tag). Absent that, we default to a symlink at the local
    iotsa checkout this example lives in -- anyone who has this file at all
    has necessarily cloned the enclosing repo, so the relative path is always
    valid, and it means local framework edits are picked up without needing
    to push first.
    """
    config_path = os.path.join(target_dir, "iotsa-config.json")
    if os.path.isfile(config_path):
        with open(config_path) as f:
            config = json.load(f)
        if config.get("iotsa"):
            return config["iotsa"]
    return f"symlink://{os.path.relpath(REPO_ROOT, target_dir)}"


def emit_standalone_ini(entries, target_dir, out):
    rel = os.path.relpath(target_dir, REPO_ROOT)
    # Kind-agnostic (source, not a hardcoded "examples/" prefix) so this also works
    # for a self-contained sandbox/ entry (#222), not just examples/.
    own = [e for e in entries if e["source"] == rel and e["ci"].get("platformio", True)]
    if not own:
        print(f"note: {rel} has no platformio-enabled variants, no standalone "
              f"platformio.ini to generate", file=sys.stderr)
        return
    # entries is ordered test/sandbox/example (see load_entries -- deliberate for
    # CI scheduling, #222), but that's the wrong default *here*: a standalone
    # example's own plain variant, not some test-only flag combination that
    # happens to share its source, is what "just run pio run" should build.
    # Stable sort: only promotes kind=="example" ahead, doesn't otherwise
    # reorder.
    own = sorted(own, key=lambda e: e["kind"] != "example")
    out.write("; PlatformIO Project Configuration File\n")
    out.write("; Generated by extras/python/gen_build_matrix.py -- do not hand-edit,\n")
    out.write("; regenerate instead:\n")
    out.write(";   python3 extras/python/gen_build_matrix.py --format=standalone-ini \\\n")
    out.write(f";     --dir={rel} -o {rel}/platformio.ini\n")
    out.write("; To pin this example against a specific published iotsa branch/tag\n")
    out.write("; instead of the local checkout, add an iotsa-config.json here:\n")
    out.write(';   {"iotsa": "https://github.com/cwi-dis/iotsa.git#develop"}\n')
    out.write(";\n")
    # A board can appear more than once (e.g. a plain variant plus a differently
    # labeled one, #222) -- suffix the
    # env name with the label whenever one is present, so two variants sharing a
    # board don't collide into the same [env:xxx] section.
    env_names = [e["board"] if not e.get("label") else f"{e['board']}-{e['label']}"
                 for e in own]
    out.write("[platformio]\n")
    out.write("src_dir = .\n")
    out.write(f"default_envs = {env_names[0]}\n\n")
    out.write("[common]\n")
    out.write("framework = arduino\n")
    out.write("lib_ldf_mode = deep\n")
    out.write("lib_compat_mode = strict\n")
    out.write(f"lib_deps = {iotsa_lib_deps(target_dir)}\n")
    out.write("monitor_speed = 115200\n\n")
    for e, env in zip(own, env_names):
        board = e["board"]
        info = BOARD_INFO[board]
        out.write(f"[env:{env}]\n")
        out.write("extends = common\n")
        out.write(f"platform = {FAMILY_PLATFORM[info['family']]}\n")
        out.write("board_build.filesystem = littlefs\n")
        out.write(f"board = {info['pio_board']}\n")
        # No ini extends chain to a board/trait section here (this file is
        # self-contained), so resolve the board's/trait's facts explicitly --
        # same reasoning as emit_github_matrix.
        if info.get("mcu"):
            out.write(f"board_build.mcu = {info['mcu']}\n")
        flags = resolved_build_flags(board, e["build_flags"])
        if flags:
            out.write(f"build_flags = {' '.join(flags)}\n")
        partitions = e.get("partitions") or info.get("partitions")
        if partitions:
            out.write(f"board_build.partitions = {partitions}\n")
        if info.get("flash_size"):
            out.write(f"board_upload.flash_size = {info['flash_size']}\n")
        if e["lib_deps"]:
            out.write("lib_deps = \n")
            out.write("    ${common.lib_deps}\n")
            for dep in e["lib_deps"]:
                out.write(f"    {dep}\n")
        out.write("\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--format", required=True,
                     choices=["board-defs-ini", "boards-md", "platformio-ini", "github-matrix", "standalone-ini"])
    ap.add_argument("--backend", choices=["platformio", "arduino"],
                     help="required for --format=github-matrix")
    ap.add_argument("--tier", choices=["full", "minimal"], default="full",
                     help="--format=github-matrix only: 'minimal' builds just the "
                          "tests/ tree plus examples explicitly marked minimal:true "
                          "(see #216); default 'full' builds everything")
    ap.add_argument("--dir", help="examples/<Name> dir, required for --format=standalone-ini")
    ap.add_argument("-o", "--output", help="write to file instead of stdout")
    args = ap.parse_args()

    entries = load_entries()

    if args.format == "standalone-ini":
        # Buffered: a directory with no platformio-enabled variants emits nothing,
        # and any stale output file (e.g. from before a variant dropped platformio
        # coverage) must be removed rather than left behind as an empty/stale file.
        if not args.dir:
            ap.error("--format=standalone-ini requires --dir")
        buf = io.StringIO()
        emit_standalone_ini(entries, os.path.join(REPO_ROOT, args.dir), buf)
        content = buf.getvalue()
        if not content:
            if args.output and os.path.exists(args.output):
                os.remove(args.output)
            return
        if args.output:
            with open(args.output, "w") as out:
                out.write(content)
        else:
            sys.stdout.write(content)
        return

    out = open(args.output, "w") if args.output else sys.stdout
    try:
        if args.format == "board-defs-ini":
            emit_board_defs_ini(out)
        elif args.format == "boards-md":
            emit_boards_md(out)
        elif args.format == "platformio-ini":
            emit_platformio_ini(entries, out)
        elif args.format == "github-matrix":
            if not args.backend:
                ap.error("--format=github-matrix requires --backend")
            emit_github_matrix(entries, args.backend, args.tier, out)
    finally:
        if args.output:
            out.close()


if __name__ == "__main__":
    main()
