<p align="center"><img src="assets/logo.png" alt="Betthermes" width="600"></p>

Ardin's Hermes Toolkit.

Personal additions for [Hermes Agent](https://hermes-agent.nousresearch.com) (tested on v0.23.x).

| Part | What it does |
|---|---|
| `/handoff_context [focus]` | Summarises the session into `handoff.md`, posts it into the chat, and from then on sends the model only the handoff message and what follows. Old messages stay in the transcript. |
| `/toolkit` | Shows which parts are active (and whether the core patch survived `hermes update`). |
| `/hermes <command>` | TUI only (core patch): runs `hermes <command>` with the real terminal (interactive wizards work, Ctrl+C stops just the command), then returns to the chat. No arguments shows `--help`. |
| `/se` | Short alias for `/sessions` (TUI core patch; quick command elsewhere). `/resume` is already built in. |
| `/effort <level>` | Alias for the built-in `/reasoning`: change reasoning effort without re-picking the model (TUI core patch; quick command elsewhere). |
| Voice input (TinyASR) | Local, CPU-only Turkish/English speech-to-text for `/voice on`. `tinyasr/setup.sh` fetches and builds [TinyASR](https://github.com/dkaraush/tinyasr) into `~/.hermes/tinyasr`. Needs `git`, `curl`, `ffmpeg`; microphone capture needs Hermes' `audio-io` extra. |
| `/sessions` fix | Core patch: hides empty, untitled launch-stub rows so the recent-sessions list shows titled sessions instead of bare IDs. |
| `/resume`  |  Short alias for `/sessions` (TUI core patch; quick command elsewhere). `/resume` is already built in. |
## Install

```bash
git clone https://github.com/ArdinyoGitHub/Betthermes.git
cd Betthermes
./install.sh            # also re-run after every `hermes update`
hermes gateway restart
```

`./install.sh --revert` removes the plugin and reverts the patches and TinyASR.

The old standalone `handoff` plugin is disabled and moved to `~/.hermes/backups/` by the installer.

## Layout

- `plugin/` — the Hermes plugin (`ardins-hermes-toolkit`), copied to `~/.hermes/plugins/`.
- `patches/tui_hermes_command.py` — adds `/hermes` to the TUI sources (`--revert` removes it); Hermes rebuilds the TUI on next start.
- `patches/tui_se_alias.py` — adds the `se` alias to the TUI's `/sessions` (`--revert` removes it).
- `patches/tui_effort_alias.py` — adds the `effort` alias to the TUI's `/reasoning` (`--revert` removes it).
- `tinyasr/` — speech-to-text installer and transcriber.
- `patches/sessions_list.py` — idempotent file patch for `hermes_cli/cli_session_mixin.py` (`--revert` restores the backup).

License: MIT
