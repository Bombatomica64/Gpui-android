#!/usr/bin/env python3
"""Opens the installed lab on a device or emulator and fails if it is broken.

    tools/smoke.py [--out DIR]      # the APK must be installed; needs adb

Cold-starts every screen in src/screens/mod.rs, then recreates the Activity and
types into a field. A screen fails if the process dies, Rust panics, the screen's
title and back button are not in the accessibility tree, or nothing is drawn.
Set ADB to use another adb command.
"""

import argparse
import os
import re
import shlex
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = "dev.gpui.mobile.lab"
ROOT = Path(__file__).resolve().parent.parent
ADB = shlex.split(os.environ.get("ADB", "adb"))
UI_DUMP = "/data/local/tmp/lab-ui.xml"


class Failure(Exception):
    pass


def adb(*args, binary=False):
    result = subprocess.run([*ADB, *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    return result.stdout if binary else result.stdout.decode(errors="replace")


def shell(command):
    return adb("shell", command)


def wait_for(what, check, timeout=40):
    deadline = time.monotonic() + timeout
    while True:
        if value := check():
            return value
        check_alive()
        if time.monotonic() > deadline:
            raise Failure(f"timed out waiting for {what}")
        time.sleep(0.5)


def check_alive():
    log = adb("logcat", "-d", "-s", "GPUI_MOBILE_LAB", "AndroidRuntime")
    if panic := re.search(r".*(PANIC|FATAL EXCEPTION).*", log):
        raise Failure(panic[0])
    if not shell(f"pidof {PACKAGE}").strip():
        raise Failure("the app is not running")


def nodes():
    """The accessibility tree. The first dump after a launch or input is empty."""
    shell(f"rm -f {UI_DUMP}; uiautomator dump {UI_DUMP}")
    xml = shell(f"cat {UI_DUMP}")
    if "<?xml" not in xml:
        return []
    return [node.attrib for node in ET.fromstring(xml[xml.index("<?xml") :]).iter("node")]


def find(text):
    """The bounds of the node with this text, if it is on screen."""
    for node in nodes():
        if text in (node["text"], node["content-desc"]):
            bounds = [int(number) for number in re.findall(r"\d+", node["bounds"])]
            if bounds[3] > bounds[1]:
                return bounds


def tap(bounds):
    if PACKAGE not in shell("dumpsys window | grep mCurrentFocus"):
        raise Failure("another window is in front")
    shell(f"input tap {(bounds[0] + bounds[2]) // 2} {(bounds[1] + bounds[3]) // 2}")


def colours():
    """How many colours the middle of the screen shows (1 or so when it is blank)."""
    raw = adb("exec-out", "screencap", binary=True)
    width, height = (int.from_bytes(raw[at : at + 4], "little") for at in (0, 4))
    pixels = raw[len(raw) - width * height * 4 :]
    rows = range(height // 6, height * 9 // 10, 7)
    return len({pixels[(y * width + x) * 4 :][:3] for y in rows for x in range(0, width, 5)})


def launch(screen):
    adb("logcat", "-c")
    shell(f"am force-stop {PACKAGE}")
    shell(f"am start -W -n {PACKAGE}/.LabActivity --es screen {shlex.quote(screen)}")


def open_screen(screen):
    empty_dumps = 0

    def shown():
        nonlocal empty_dumps
        texts = {text for node in nodes() for text in (node["text"], node["content-desc"])}
        if texts - {""}:
            # The catalog lists some titles too; only a screen has a "Catalog" back button.
            return {screen, "Catalog"} <= texts
        # Each dump turns accessibility on and off again, and the next frame drops the
        # tree. A screen that animates (Feedback, Chat) is empty every time, so after a
        # few dumps take the app's word for which screen it opened.
        empty_dumps += 1
        log = adb("logcat", "-d", "-s", "GPUI_MOBILE_LAB")
        return empty_dumps >= 4 and f"push screen: {screen} (" in log

    launch(screen)
    wait_for(f"the screen {screen!r}", shown)
    wait_for("something to be drawn", lambda: colours() > 8)


def recreate_activity():
    launch("Native Views")
    bounds = wait_for("the button", lambda: find("Recreate Activity"))
    pid = shell(f"pidof {PACKAGE}")
    adb("logcat", "-c")
    tap(bounds)
    wait_for(
        "the new Activity",
        lambda: "LabActivity.onCreate" in adb("logcat", "-d", "-s", "GPUI_MOBILE_LAB"),
    )
    wait_for("the screen to come back", lambda: find("Recreate Activity"))
    wait_for("something to be drawn", lambda: colours() > 8)
    if shell(f"pidof {PACKAGE}") != pid:
        raise Failure("the process was restarted")


def type_in_a_field():
    launch("Lists & Trees")
    bounds = wait_for("the search field", lambda: find("Search contacts…"))
    tap(bounds)
    wait_for("the keyboard", lambda: "mInputShown=true" in shell("dumpsys input_method"))
    shell("input text Chiara")
    wait_for("the typed text", lambda: find("Chiara"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", action="append", help="run this check; may be repeated")
    parser.add_argument("--out", type=Path, default=ROOT / "dist/smoke", help="screenshots and logs")
    options = parser.parse_args()
    out = options.out
    out.mkdir(parents=True, exist_ok=True)

    source = (ROOT / "src/screens/mod.rs").read_text()
    screens = re.findall(r'^\s*screen!\(\s*"([^"]+)"', source, re.MULTILINE)
    if not screens:
        sys.exit("no screens found in src/screens/mod.rs")
    checks = [(screen, lambda screen=screen: open_screen(screen)) for screen in screens]
    checks += [("recreate the Activity", recreate_activity), ("type in a field", type_in_a_field)]

    if options.only:
        checks = [check for check in checks if check[0] in options.only]

    failed = []
    for name, check in checks:
        start = time.monotonic()
        try:
            check()
            check_alive()
            print(f"ok    {name} ({time.monotonic() - start:.0f}s)", flush=True)
        except (Failure, subprocess.TimeoutExpired) as error:
            failed.append(name)
            print(f"FAIL  {name}: {error}", flush=True)
            (out / f"{slug(name)}.log").write_text(adb("logcat", "-d"))
        (out / f"{slug(name)}.png").write_bytes(adb("exec-out", "screencap -p", binary=True))
        # A build that never starts fails every screen the same way.
        if len(failed) == 3 and len(failed) == checks.index((name, check)) + 1:
            print("the first three checks failed; stopping", flush=True)
            break

    print(f"{len(failed)} failed" if failed else f"all {len(checks)} checks passed")
    sys.exit(bool(failed))


def slug(name):
    return re.sub(r"\W+", "-", name.lower()).strip("-")


if __name__ == "__main__":
    main()
