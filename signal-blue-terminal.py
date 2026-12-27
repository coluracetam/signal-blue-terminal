#!/usr/bin/env python3
"""Blue Terminal for Signal Desktop, from the theme of that name in coluracetam/dark-themes.

Signal has no theme setting, so this recolors the dark-mode rules in the stylesheets inside its
app.asar. Only stylesheets change, never code, and light mode keeps Signal's own look.

  sudo python3 signal-blue-terminal.py install     theme Signal, and again after every update
  sudo python3 signal-blue-terminal.py uninstall   put Signal's own files back
       python3 signal-blue-terminal.py build OUT   write a themed app.asar to OUT, installing nothing

Options for install and build:
  --depth black|darker|original   how dark the surfaces are, as in /dark-theme (default: darker)
  --keep-font                     keep Signal's font instead of the system's monospace one
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys
from pathlib import Path

ASAR = Path("/usr/lib/signal-desktop/resources/app.asar")
HOME = Path("/usr/local/lib/signal-blue-terminal")
SAVED = Path("/var/lib/signal-blue-terminal/app.asar")
HOOK = Path("/etc/pacman.d/hooks/signal-blue-terminal.hook")
SHEETS = ("stylesheets/manifest.css", "stylesheets/manifest_bridge.css", "stylesheets/tailwind.css")
MARK = "/* signal-blue-terminal */"

# ---------------------------------------------------------------- palette, from hooks/themes.ts

SURFACES = ("#0a0f18", "#0c121d", "#0f1622", "#121a28")
KEPT = {"black": (0, 0.25, 0.36, 0.46), "darker": (0.3, 0.4, 0.48, 0.56), "original": (1, 1, 1, 1)}
TEXT, SECOND, MUTED, WORDS = "#40c6ff", "#009bff", "#008af2", "#00a6ff"
ACCENT, DANGER, SUCCESS, WARNING, CONFLICT = "#0080ff", "#ff5a5f", "#00d4c0", "#ffc02e", "#ff9340"
# Text on a filled color. Pale, because it also lands on any chat color picked in Signal.
ON = "#e3f4ff"


def rgb(color):
    return [int(color[at:at + 2], 16) for at in (1, 3, 5)]


def mix(under, over, amount):
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in zip(rgb(under), rgb(over)))


def fade(color, alpha):
    return f"rgba({','.join(map(str, rgb(color)))},{alpha:g})"


class Look:
    """Every color the theme uses at one depth."""

    def __init__(self, depth):
        page, card, panel, menu = (mix("#000000", one, kept) for one, kept in zip(SURFACES, KEPT[depth]))
        self.page, self.card, self.panel, self.menu = page, card, panel, menu
        self.raised, self.higher, self.highest = (mix(menu, ACCENT, much) for much in (0.12, 0.20, 0.30))
        self.incoming, self.outgoing = mix(menu, ACCENT, 0.09), mix(page, ACCENT, 0.38)
        self.faint, self.off = mix(page, MUTED, 0.8), mix(page, MUTED, 0.5)

        # Signal's grays in dark mode, by what they color.
        self.ink = {
            "#ffffff": TEXT, "#f6f6f6": TEXT, "#e9e9e9": TEXT, "#dedede": TEXT, "#c6c6c6": SECOND,
            "#b9b9b9": SECOND, "#848484": MUTED, "#5e5e5e": self.off, "#1b1b1b": page, "#121212": page,
            "#000000": page,
        }
        self.fill = {
            **self.ink, "#5e5e5e": self.highest, "#545454": self.highest, "#4a4a4a": self.higher,
            "#3b3b3b": self.raised, "#343434": self.raised, "#2e2e2e": self.menu, "#262626": self.panel,
            "#1b1b1b": card, "#121212": page,
        }
        self.line = {
            **self.fill, "#848484": fade(ACCENT, 0.6), "#5e5e5e": fade(ACCENT, 0.45),
            "#4a4a4a": fade(ACCENT, 0.35), "#3b3b3b": fade(ACCENT, 0.28), "#2e2e2e": fade(ACCENT, 0.2),
        }
        # Signal's blue, red, green and yellow, the same in light and dark mode.
        self.button = "#0068d0"
        self.bright = {"#6191f3": WORDS, "#abc4f8": TEXT, "#b0c8f9": TEXT, "#f44336": DANGER,
                       "#ff261f": DANGER, "#4caf50": SUCCESS, "#6ce27c": SUCCESS, "#ffd624": WARNING}
        self.tokens = self.make_tokens()

    def make_tokens(self):
        """The dark half of Signal's own design tokens, --axo-color-*."""
        tokens = {
            "label-primary": TEXT, "label-secondary": SECOND, "label-placeholder": self.faint,
            "label-disabled": self.off, "label-primary-oncolor": ON, "label-secondary-oncolor": fade(ON, 0.78),
            "label-disabled-oncolor": fade(ON, 0.4), "label-primary-inverted": self.page,
            "label-disabled-inverted": fade(self.page, 0.4), "label-accent": WORDS,
            "label-affirmative": SUCCESS, "label-warning": WARNING, "label-safety": CONFLICT,
            "label-destructive": DANGER,
            "surface-primary": self.page, "surface-secondary": self.card, "surface-tertiary": self.panel,
            "surface-card": fade(ACCENT, 0.08), "surface-message-incoming": self.incoming,
            "surface-message-outgoing": self.outgoing,
            "material-primary": fade(self.panel, 0.94), "material-secondary": fade(self.menu, 0.94),
            "material-tertiary": fade(self.raised, 0.94), "material-tertiary-pressed": fade(self.higher, 0.94),
            "material-quaternary": fade(self.raised, 0.94), "material-quaternary-pressed": fade(self.higher, 0.94),
            "material-dim-primary": fade(self.highest, 0.94), "material-dialog": fade(self.menu, 0.97),
            "fill-primary": fade(ACCENT, 0.16), "fill-primary-pressed": fade(ACCENT, 0.26),
            "fill-secondary": fade(ACCENT, 0.24), "fill-secondary-pressed": fade(ACCENT, 0.32),
            "fill-tertiary": fade(ACCENT, 0.36), "fill-control": fade(ACCENT, 0.18),
            "fill-control-pressed": fade(ACCENT, 0.26), "fill-inverted": TEXT, "fill-inverted-pressed": SECOND,
            "fill-onmessage-incoming-primary": fade(ACCENT, 0.2),
            "fill-onmessage-incoming-primary-pressed": fade(ACCENT, 0.28),
            "fill-onmessage-outgoing-primary": fade(ON, 0.16),
            "fill-onmessage-outgoing-primary-pressed": fade(ON, 0.22),
            "fill-onmessage-outgoing-secondary": fade(ON, 0.55),
            "fill-accent": self.button, "fill-accent-pressed": "#0072e3",
            "fill-affirmative": "#00786b", "fill-affirmative-pressed": "#008374",
            "fill-warning-bright": WARNING, "fill-warning-bright-pressed": "#f0b01f",
            "fill-destructive": "#c8323a", "fill-destructive-pressed": "#d23b43",
            "border-primary": fade(ACCENT, 0.2), "border-secondary": fade(ACCENT, 0.34),
            "border-selected": TEXT, "border-focused-inner": self.page, "border-focused-outer": TEXT,
            "deprecated-border-error": DANGER, "legacy-conversation-header-bg": self.page,
            "legacy-signal-conversation-bg": self.panel, "legacy-official-chat-badge-bg": fade(ACCENT, 0.32),
            "legacy-official-chat-badge-text": TEXT, "legacy-signal-chat-message-bg": self.outgoing,
        }
        for name, color in (("accent", ACCENT), ("affirmative", SUCCESS), ("warning", WARNING),
                            ("safety", CONFLICT), ("destructive", DANGER)):
            if name != "safety":
                tokens[f"label-{name}-disabled"] = fade(color, 0.4)
            tokens[f"fill-{name}-tint"] = fade(color, 0.16)
            tokens[f"fill-{name}-tint-pressed"] = fade(color, 0.24)
        return tokens

    def extras(self, keep_font):
        """What no color swap can do. The default bubble's gradient is written into the page itself."""
        bubble = '.dark-theme .module-message__container--outgoing[style*="#0552f0"]'
        quote = '.dark-theme .module-quote[style*="#0552f0"]'
        rules = [
            f"{bubble}{{background:{self.outgoing};box-shadow:inset 0 0 0 1px {fade(ACCENT, 0.55)}}}",
            f"{quote}{{background:{fade(ACCENT, 0.2)};--module-quote-color-border:{ACCENT}!important}}",
            f"{quote} .module-quote__primary{{border-inline-start-color:{ACCENT}}}",
            f".dark-theme .module-message__container--incoming{{box-shadow:inset 0 0 0 1px {fade(ACCENT, 0.28)}}}",
            f".dark-theme .module-message__text--incoming{{color:{WORDS}}}",
            f".dark-theme .module-message__text--incoming a{{color:{TEXT}}}",
            ".dark-theme .module-message__text{font-weight:500}",
            # Pale text needs a deeper fill than the icons that share these two colors.
            f".dark-theme .NavTabs__ItemUnreadBadge{{background-color:{self.tokens['fill-destructive']}}}",
            f".dark-theme .CallsNewCall__ItemActionButton--join-call{{background-color:{self.tokens['fill-affirmative']}}}",
            f".dark-theme ::selection{{background:{fade(ACCENT, 0.5)};color:{ON}}}",
        ]
        if not keep_font:
            rules.append('.dark-theme{--font-sans:monospace,"Signal Emoji Large","Signal Emoji Small",sans-serif}')
            rules.append(".dark-theme .ListTile__content{font-family:var(--font-sans)}")
        return "\n".join(rules)


# ---------------------------------------------------------------- recoloring

COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|(?:rgba?|hsla?)\((?!from)[^()]*\)")
INK = re.compile(r"^(color|fill|stroke|caret-color|text-decoration.*|-webkit-text-.*)$")
LINE = re.compile(r"^(border|outline|box-shadow|--tw-ring|--tw-shadow)")
# People who ask for more contrast, or their own colors, keep what Signal gives them.
KEEP = re.compile(r"prefers-contrast|forced-colors|@media print|@font-face|@page")


def read_color(text):
    """A color as (six-digit hex, alpha), or None for one that isn't plain."""
    if text.startswith("#"):
        digits = text[1:]
        if len(digits) in (3, 4):
            digits = "".join(one * 2 for one in digits)
        if len(digits) not in (6, 8):
            return None
        return "#" + digits[:6].lower(), int(digits[6:], 16) / 255 if len(digits) == 8 else 1.0
    parts = re.findall(r"[\d.]+%?", text)
    if len(parts) not in (3, 4):
        return None
    alpha = float(parts[3].rstrip("%")) / (100 if parts[3].endswith("%") else 1) if len(parts) == 4 else 1.0
    if text.startswith("rgb"):
        if any(one.endswith("%") for one in parts[:3]):
            return None
        return "#" + "".join(f"{round(float(one)):02x}" for one in parts[:3]), alpha
    if float(parts[1].rstrip("%")) != 0:
        return None
    return "#" + f"{round(float(parts[2].rstrip('%')) * 2.55):02x}" * 3, alpha


def solid(color, alpha):
    return color if alpha == 1 or color.startswith("rgba") else fade(color, alpha)


def nearest_gray(table, color):
    """Signal darkens a few grays in place, so an unlisted gray takes the closest listed one."""
    red, green, blue = rgb(color)
    if max(red, green, blue) - min(red, green, blue) > 2:
        return None
    return table[min(table, key=lambda one: abs(rgb(one)[0] - red))]


def in_dark(look, prop, text):
    """A color that only dark mode uses."""
    read = read_color(text)
    if read is None:
        return text
    color, alpha = read
    if color == "#000000" and alpha < 1:
        return text
    if color == "#ffffff" and alpha < 1:
        return fade(ON if INK.match(prop) else TEXT, alpha)
    brand = in_both(look, prop, text)
    if brand is not None:
        return brand
    table = look.ink if INK.match(prop) else look.line if LINE.match(prop) else look.fill
    new = table.get(color) or nearest_gray(table, color)
    return text if new is None else solid(new, alpha)


def in_both(look, prop, text):
    """Signal's brand and status colors, which light mode uses too. None for any other color."""
    read = read_color(text)
    if read is None:
        return None
    color, alpha = read
    if color in ("#2c6bed", "#3b45fd", "#406ec9", "#315ff4"):
        is_fill = not INK.match(prop) and not LINE.match(prop)
        return solid(look.button if is_fill and alpha == 1 else WORDS if INK.match(prop) else ACCENT, alpha)
    new = look.bright.get(color)
    return None if new is None else solid(new, alpha)


def split_pair(text, start):
    """Where the comma and the closing bracket are, for the light-dark( that opens at start."""
    depth, comma = 0, None
    for at in range(start, len(text)):
        if text[at] == "(":
            depth += 1
        elif text[at] == ")":
            depth -= 1
            if depth == 0:
                return comma, at
        elif text[at] == "," and depth == 1 and comma is None:
            comma = at
    return None, None


def recolor(look, prop, value, is_dark, found):
    token = prop.removeprefix("--axo-color-") if prop.startswith("--axo-color-") else None
    out, at = [], 0

    def plain(text):
        if is_dark:
            return COLOR.sub(lambda one: in_dark(look, prop, one.group()), text)

        def swap(one):
            new = in_both(look, prop, one.group())
            return one.group() if new is None else f"light-dark({one.group()},{new})"
        return text if token else COLOR.sub(swap, text)

    while (start := value.find("light-dark(", at)) != -1:
        comma, end = split_pair(value, start + len("light-dark"))
        if comma is None:
            break
        dark = value[comma + 1:end]
        if token in look.tokens:
            found.add(token)
            dark = look.tokens[token]
        else:
            dark = COLOR.sub(lambda one: in_dark(look, prop, one.group()), dark)
        out += [plain(value[at:start]), value[start:comma + 1], dark, ")"]
        at = end + 1
    return "".join(out) + plain(value[at:])


def recolor_sheet(look, css, found):
    """Walks a stylesheet's rules, nested ones too, and recolors each declaration in place."""
    out, stack, begin, at = [], [], 0, 0

    def declaration(text):
        prop, colon, value = text.partition(":")
        if not colon or not stack or any(KEEP.search(one) for one in stack):
            return text
        is_dark = any(".dark-theme" in one for one in stack)
        return prop + colon + recolor(look, prop.strip(), value, is_dark, found)

    while at < len(css):
        char = css[at]
        if css.startswith("/*", at):
            end = css.index("*/", at) + 2
            if not css[begin:at].strip():
                out.append(css[begin:end])
                begin = end
            at = end
            continue
        if char == "\\":
            at += 2
            continue
        if char in "\"'":
            at += 1
            while css[at] != char:
                at += 2 if css[at] == "\\" else 1
        elif char == "(":
            depth = 0
            while True:
                if css[at] in "\"'":
                    quote = css[at]
                    at += 1
                    while css[at] != quote:
                        at += 2 if css[at] == "\\" else 1
                elif css[at] == "\\":
                    at += 1
                elif css[at] == "(":
                    depth += 1
                elif css[at] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                at += 1
        elif char == "{":
            stack.append(css[begin:at])
            out.append(css[begin:at + 1])
            begin = at + 1
        elif char in ";}":
            out.append(declaration(css[begin:at]) + char)
            begin = at + 1
            if char == "}":
                stack.pop()
        at += 1
    if stack:
        raise ValueError("a rule in the stylesheet never closes")
    return "".join(out) + css[begin:]


# ---------------------------------------------------------------- the app archive

class Archive:
    """An Electron app.asar: a JSON list of files, then their bytes end to end."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as file:
            four, size, _, length = struct.unpack("<4I", file.read(16))
            if four != 4:
                raise ValueError(f"{path} is not an app.asar")
            self.header = json.loads(file.read(length))
        self.base = 8 + size

    def entry(self, name):
        node = self.header
        for part in name.split("/"):
            node = node["files"][part]
        return node

    def read(self, name):
        entry = self.entry(name)
        with open(self.path, "rb") as file:
            file.seek(self.base + int(entry["offset"]))
            return file.read(entry["size"])

    def write(self, out, changed):
        """Writes a copy with some files changed. Their new bytes go last, so no other file moves."""
        end = os.path.getsize(self.path) - self.base
        for name, data in changed.items():
            entry = self.entry(name)
            entry.update(size=len(data), offset=str(end))
            if "integrity" in entry:
                step = entry["integrity"]["blockSize"]
                entry["integrity"].update(
                    hash=hashlib.sha256(data).hexdigest(),
                    blocks=[hashlib.sha256(data[at:at + step]).hexdigest() for at in range(0, len(data) or 1, step)],
                )
            end += len(data)
        text = json.dumps(self.header, separators=(",", ":"), ensure_ascii=False).encode()
        padded = text + b"\0" * (-len(text) % 4)
        with open(self.path, "rb") as source, open(out, "wb") as file:
            file.write(struct.pack("<4I", 4, len(padded) + 8, len(padded) + 4, len(text)) + padded)
            source.seek(self.base)
            shutil.copyfileobj(source, file, 1 << 20)
            for data in changed.values():
                file.write(data)


def is_themed(path):
    return MARK.encode() in Archive(path).read(SHEETS[0])[-8192:]


def build(source, out, depth, keep_font):
    archive, look, found, changed = Archive(source), Look(depth), set(), {}
    for name in SHEETS:
        css = archive.read(name).decode("utf-8")
        new = recolor_sheet(look, css, found)
        changed[name] = f"{new}\n{MARK}\n{look.extras(keep_font)}\n".encode()
    if missing := sorted(set(look.tokens) - found):
        print(f"note: this Signal has no {', '.join(missing)}; those colors stay as Signal sets them")
    archive.write(out, changed)


# ---------------------------------------------------------------- installing

def put(source, target):
    """Swaps a file in whole, so Signal never sees half of one. The running app keeps the old one."""
    fresh = target.with_name(target.name + ".new")
    shutil.copyfile(source, fresh)
    os.chmod(fresh, 0o644)
    os.replace(fresh, target)


def apply(depth, keep_font):
    if not is_themed(ASAR):
        SAVED.parent.mkdir(parents=True, exist_ok=True)
        put(ASAR, SAVED)
    elif not SAVED.exists():
        sys.exit("Signal is themed but its own app.asar was not saved. Reinstall signal-desktop, then try again.")
    fresh = ASAR.with_name("app.asar.new")
    try:
        build(SAVED, fresh, depth, keep_font)
        os.chmod(fresh, 0o644)
        os.replace(fresh, ASAR)
    finally:
        fresh.unlink(missing_ok=True)


def install(depth, keep_font):
    apply(depth, keep_font)
    HOME.mkdir(parents=True, exist_ok=True)
    script = HOME / "signal-blue-terminal.py"
    if Path(__file__).resolve() != script:
        put(__file__, script)
    HOOK.parent.mkdir(parents=True, exist_ok=True)
    HOOK.write_text(
        "[Trigger]\nOperation = Install\nOperation = Upgrade\nType = Package\nTarget = signal-desktop\n\n"
        "[Action]\nDescription = Theming Signal with Blue Terminal...\nWhen = PostTransaction\n"
        f"Exec = /usr/bin/python3 -I {script} apply --depth {depth}{' --keep-font' if keep_font else ''}\n"
    )
    print("Blue Terminal is on. Quit Signal from its menu (File > Quit) and open it again.")


def uninstall():
    HOOK.unlink(missing_ok=True)
    if is_themed(ASAR):
        if not SAVED.exists():
            sys.exit("Signal's own app.asar was not saved. Reinstall signal-desktop to get it back.")
        put(SAVED, ASAR)
    shutil.rmtree(SAVED.parent, ignore_errors=True)
    shutil.rmtree(HOME, ignore_errors=True)
    print("Signal has its own look again. Quit it and open it again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("install", "uninstall", "apply", "build"))
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("--depth", choices=tuple(KEPT), default="darker")
    parser.add_argument("--keep-font", action="store_true")
    args = parser.parse_args()

    if args.command == "build":
        if args.out is None:
            parser.error("build needs a file to write to")
        return build(SAVED if is_themed(ASAR) else ASAR, args.out, args.depth, args.keep_font)
    if os.geteuid() != 0:
        sys.exit(f"{args.command} changes files in /usr/lib, so run it with sudo.")
    if args.command == "uninstall":
        return uninstall()
    return (install if args.command == "install" else apply)(args.depth, args.keep_font)


if __name__ == "__main__":
    main()
