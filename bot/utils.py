# bot/utils.py
"""
Utility helpers for the chatbot CLI.

Contents:
- ANSI color constants for terminal coloring
- loading_animation(stop_event): spinner to show while waiting for API
- color_text(text, color): returns colored string (for printing)
- print_colored(role, text): prints message with color based on role

Short explainer:
- ANSI escape codes: special strings that tell the terminal to change text color.
  Think of them like HTML <span style="color"> but for your terminal.
- threading.Event (stop_event): a thread-safe flag used to tell the spinner to stop.
  Imagine a red traffic-light that the API thread switches to green when it's done.
"""

from typing import Optional
import itertools
import time
import threading
import re

# ----------------- ANSI color codes -----------------
# These are standard terminal codes. If a terminal doesn't support them it will
# --- ANSI Colors ---
GREEN = "\033[92m"   # User input
CYAN = "\033[96m"    # Bot prefix / highlight
YELLOW = "\033[93m"  # Info / system
RED = "\033[91m"     # Errors
WHITE = "\033[97m"   # Main bot text
BOLD = "\033[1m"
RESET = "\033[0m"

# ----------------- Spinner / loading animation -----------------
def loading_animation(stop_event: threading.Event, prefix: str = "🤖 Bot: Thinking... "):
    """
    Simple spinner that runs until `stop_event` is set.

    Args:
        stop_event: threading.Event instance used to stop the spinner from another thread.
                    This is the common pattern: API thread does work, then sets stop_event.
        prefix: small message shown before spinner.

    How it works (simple):
    - Creates a repeating sequence of characters ('-', '/', '|', '\\').
    - Every 0.1s prints the next char with carriage return '\r' to overwrite the same line.
    - When stop_event.is_set() becomes True, function cleans up the line and returns.

    Note: This function should be run in its own thread:
        spinner_thread = threading.Thread(target=loading_animation, args=(stop_event,))
        spinner_thread.start()
    """
    spinner = itertools.cycle(["-", "/", "|", "\\"])
    try:
        while not stop_event.is_set():
            char = next(spinner)
            # end='\r' returns cursor to line start so next print overwrites it
            print(f"{CYAN}{prefix}{char}{RESET}", end="\r", flush=True)
            time.sleep(0.1)
    except Exception:
        # If anything weird happens, just stop spinner gracefully
        pass
    finally:
        # Clear the spinner line when done (print spaces then carriage return)
        print(" " * (len(prefix) + 4), end="\r", flush=True)


# ----------------- Small printing helpers -----------------
def color_text(text: str, color: str) -> str:
    """Return the text wrapped in ANSI color codes."""
    return f"{color}{text}{RESET}"


def print_colored(role: str, text: str, end: str = "\n"):
    """
    Print text with color chosen from role.
    role: 'user' -> green, anything else -> cyan (bot/info)
    Useful wrapper so other modules don't use ANSI codes directly.
    """
    if role.lower() == "user":
        print(color_text(f"{role}: {text}", GREEN), end=end)
    else:
        print(color_text(f"{role}: {text}", CYAN), end=end)


# ----------------- Optional helper: safe_truncate -----------------
def safe_truncate(text: Optional[str], max_len: int = 1000) -> str:
    """
    Truncate very long messages before saving to history to avoid huge JSON files.
    Keeps the end of the message (useful for long outputs).
    """
    if not text:
        return ""
    text = str(text)
    if len(text) <= max_len:
        return text
    # keep last max_len characters and prefix with a note
    return f"...[truncated-{len(text)-max_len} chars]..." + text[-max_len:]

def format_bot_text(text: str) -> str:
    """
    Apply simple color and style formatting to bot text.
    Supports:
    - [red]...[/red], [green]...[/green], etc.
    - **bold** to BOLD white
    - `code` blocks → yellow
    """
    # Replace custom color tags
    text = re.sub(r"\[red\](.*?)\[/red\]", f"{RED}\\1{RESET}", text, flags=re.DOTALL)
    text = re.sub(r"\[green\](.*?)\[/green\]", f"{GREEN}\\1{RESET}", text, flags=re.DOTALL)
    text = re.sub(r"\[yellow\](.*?)\[/yellow\]", f"{YELLOW}\\1{RESET}", text, flags=re.DOTALL)
    text = re.sub(r"\[cyan\](.*?)\[/cyan\]", f"{CYAN}\\1{RESET}", text, flags=re.DOTALL)

    # Bold markdown style **bold**
    text = re.sub(r"\*\*(.*?)\*\*", f"{BOLD}{WHITE}\\1{RESET}", text)

    # Inline code like `code`
    text = re.sub(r"`(.*?)`", f"{YELLOW}`\\1`{RESET}", text)

    # Optionally color headings
    text = re.sub(r"^#+\s*(.*)", f"{CYAN}{BOLD}\\1{RESET}", text, flags=re.MULTILINE)

    return text

def interpret_ansi_sequences(s: str) -> str:
    """
    Convert literal escape sequences like '\\033[31m' into actual ANSI escapes.
    Example: '\\033[31mRed\\033[0m' → real red text.
    """
    if not isinstance(s, str):
        return s
    # Replace literal "\033" or "\\x1b" with actual ESC char (chr(27))
    return s.replace("\\033", "\033").replace("\\x1b", "\033")
