# Syncyard

[![Version](https://img.shields.io/github/v/release/mg-omarchy-plugins/syncyard-bar-widget?label=version)](https://github.com/mg-omarchy-plugins/syncyard-bar-widget/releases)

The local AI model that is running, in [Omarchy](https://omarchy.org)'s bar, with
[Syncyard](https://github.com/mamounalghaslan/syncyard) one click away.

The icon is a circle with two arrows: an outline while nothing runs, filled while
a model does, pulsing while one loads, and red when loading failed. Click it to
see which model it is, with what context, how much GPU memory is in use and for
how long it has been running, and to unload it. **Open Syncyard** opens Syncyard
in a window of its own, where you pick and load models.

<img src="screenshot.png" alt="The window below the icon: the running model with its runtime, version, context, GPU memory and running time, and the buttons Unload and Open Syncyard" width="420">

## Install

```sh
omarchy plugin add https://github.com/mg-omarchy-plugins/syncyard-bar-widget
omarchy plugin enable mg.syncyard --section tray
~/.config/omarchy/plugins/mg.syncyard/setup install
```

The last step puts Syncyard in the app launcher. If Syncyard isn't installed, it
offers to install it from GitHub with `uv`.

To remove it, run `setup remove` first and then `omarchy plugin remove mg.syncyard`.
Syncyard itself stays.

## Without Syncyard

The icon also works alone. It then finds a model server that you started
yourself, if its program is one of those in the settings (llama.cpp's, Basalt's,
qwentts.cpp's and stable-diffusion.cpp's to begin with) and it answers
`/v1/models`. whisper.cpp's and CrispEmbed's servers don't, so those are only
seen with Syncyard. It shows the model, the program, its port and the GPU's
memory. It never stops a server that Syncyard didn't start, with or without
Syncyard.

## What it asks, and how often

Only this PC, never the internet. It asks Syncyard every 5 seconds, and every
second while its window is open or a model loads. Without Syncyard it looks
through your own processes every 10 seconds. The GPU is only asked while the
window is open, so the icon doesn't keep it awake; for that, Syncyard has to be
0.4.0 or newer.

## Settings

In the bar's settings, or with `omarchy bar set mg.syncyard <setting> <value>`:

| | |
|---|---|
| `address` | Where Syncyard is on this PC. Normally `http://127.0.0.1:9930` |
| `programs` | The model servers to look for without Syncyard, with commas between |

## Keys

In the window, the arrow keys choose a button and Enter presses it. To open it
with a key of your own, run `omarchy-shell mg.syncyard toggle`.

## Tests

```sh
node --test tests/
python3 -B -m unittest discover -s tests
```

## Versions

The [releases page](https://github.com/mg-omarchy-plugins/syncyard-bar-widget/releases) says what changed in each version. The middle number goes up for new features, the last one for fixes. `omarchy plugin update mg.syncyard` brings the newest.

## License

[MIT](LICENSE)
