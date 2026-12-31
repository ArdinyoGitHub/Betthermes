#!/usr/bin/env python3
"""/hermes <command> in the TUI: run `hermes …` with the real terminal, then return to the chat.
Adds one TUI source file and registers it; Hermes rebuilds the TUI from the changed sources.
Idempotent. --revert removes both."""
import sys
from pathlib import Path

SLASH = Path.home() / ".hermes/hermes-agent/ui-tui/src/app/slash"
CMD = SLASH / "commands/toolkitHermes.ts"
REG = SLASH / "registry.ts"

IMPORT_AFTER = "import { debugCommands } from './commands/debug.js'\n"
IMPORT = "import { toolkitHermesCommands } from './commands/toolkitHermes.js'\n"
ENTRY_AFTER = "  ...debugCommands"
ENTRY = ",\n  ...toolkitHermesCommands"

SOURCE = """// Added by Ardin's Hermes Toolkit (patches/tui_hermes_command.py).
import { spawn } from 'node:child_process'
import { homedir } from 'node:os'
import { join } from 'node:path'

import { withInkSuspended } from '@hermes/ink'

import type { SlashCommand } from '../types.js'

const runner = () =>
  join(process.env.HERMES_HOME?.trim() || join(homedir(), '.hermes'), 'plugins/ardins-hermes-toolkit/run_hermes.py')

export const toolkitHermesCommands: SlashCommand[] = [
  {
    help: 'run a `hermes <command>` without leaving the chat',
    name: 'hermes',
    run: (arg, ctx) => {
      const rest = arg.trim() || '--help'

      // The line goes through a shell so quoted arguments survive; the user typed it.
      void withInkSuspended(
        () =>
          new Promise<void>(resolve => {
            const child = spawn(
              'python3',
              ['-I', runner(), 'sh', '-c', `exec "$0" ${rest}`, process.env.HERMES_BIN?.trim() || 'hermes'],
              { stdio: 'inherit' }
            )

            child.on('error', err => {
              ctx.transcript.sys(`/hermes: ${err.message}`)
              resolve()
            })
            child.on('exit', code => {
              ctx.transcript.sys(`hermes ${rest} → ${code === 0 ? 'ok' : `exit ${code}`}`)
              resolve()
            })
          })
      )
    }
  }
]
"""


def main() -> None:
    reg = REG.read_text(encoding="utf-8")
    if "--revert" in sys.argv:
        REG.write_text(reg.replace(IMPORT, "").replace(ENTRY, ""), encoding="utf-8")
        CMD.unlink(missing_ok=True)
        print("reverted")
        return
    if IMPORT not in reg:
        if IMPORT_AFTER not in reg or ENTRY_AFTER not in reg:
            sys.exit("target code not found (hermes updated?) — patch needs review")
        reg = reg.replace(IMPORT_AFTER, IMPORT_AFTER + IMPORT, 1).replace(ENTRY_AFTER, ENTRY_AFTER + ENTRY, 1)
        REG.write_text(reg, encoding="utf-8")
    CMD.write_text(SOURCE, encoding="utf-8")
    print("patched")


if __name__ == "__main__":
    main()
