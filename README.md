# Blue Terminal for Signal

A dark theme for Signal Desktop on Arch Linux: electric blue, monospaced text on near-black. It is the Signal version of Blue Terminal from [dark-themes](https://github.com/coluracetam/dark-themes), a set of themes for Claude Code.

![Signal in Blue Terminal: a list of chats beside a conversation, with incoming messages in blue on near-black and outgoing ones in deep blue bubbles](preview.png)

The chats in the picture are made up.

## Requirements

- The `signal-desktop` package on Arch Linux or a distribution based on it. The script expects Signal in `/usr/lib/signal-desktop` and uses a pacman hook, so Flatpak, Snap and `.deb` installs won't work.
- Python 3.9 or later.
- Signal's own theme set to dark, or to follow a dark system theme.

Made and tested on Signal 8.39.3. The in-call screen and stories have not been checked.

## Install

```sh
git clone https://github.com/coluracetam/signal-blue-terminal.git
cd signal-blue-terminal
sudo python3 signal-blue-terminal.py install
```

Then quit Signal with **File > Quit** and open it again.

| Option | What it does |
| --- | --- |
| `--depth black`, `darker` or `original` | Sets how dark the surfaces are; `darker` is the default |
| `--keep-font` | Keeps Signal's font instead of the system's monospace one |

To change an option later, run `install` again with it.

## Go back

```sh
sudo python3 /usr/local/lib/signal-blue-terminal/signal-blue-terminal.py uninstall
```

This puts Signal's own file back and removes everything the script added.

## How it works

Signal has no theme setting, so the script recolors the dark-mode rules in the stylesheets inside Signal's `app.asar`. It changes stylesheets only, never code. Light mode and any chat colors you picked stay as they are.

| Path | What it is |
| --- | --- |
| `/usr/lib/signal-desktop/resources/app.asar` | Signal's app file, themed |
| `/var/lib/signal-blue-terminal/app.asar` | Signal's own copy of that file, for going back |
| `/usr/local/lib/signal-blue-terminal/` | A copy of the script, for the hook |
| `/etc/pacman.d/hooks/signal-blue-terminal.hook` | Themes Signal again after each update |

If an update changes Signal so much that the script can't theme it, Signal keeps its normal look. While the theme is on, `pacman -Qkk signal-desktop` reports `app.asar` as altered.

To see what the script makes without installing it, run `python3 signal-blue-terminal.py build themed.asar`.

## Change the colors

The palette is at the top of `signal-blue-terminal.py`, and `Look` below it says which color goes where. After a change, run `install` again.

This is a community theme, not a Signal product.

## License

[MIT](LICENSE)
