"""Run a command as the terminal's foreground job, so Ctrl+C reaches only it (not the TUI)."""
import os
import signal
import subprocess
import sys
import termios


def main(argv):
    fd = sys.stdin.fileno()
    old_group = os.tcgetpgrp(fd)
    signal.signal(signal.SIGTTOU, signal.SIG_IGN)  # needed to take the terminal back
    code = 1
    try:
        child = subprocess.Popen(argv, process_group=0)
        os.tcsetpgrp(fd, child.pid)
        os.kill(child.pid, signal.SIGCONT)  # in case it read before it owned the terminal
        code = child.wait()
    except OSError as exc:
        print(exc)
    finally:
        os.tcsetpgrp(fd, old_group)

    saved = termios.tcgetattr(fd)
    quiet = termios.tcgetattr(fd)
    quiet[3] &= ~termios.ISIG  # Ctrl+C at the pause must not close the TUI
    try:
        termios.tcsetattr(fd, termios.TCSAFLUSH, quiet)
        print("\n[Enter: Hermes'e dön] ", end="", flush=True)
        sys.stdin.readline()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
