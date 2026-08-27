import sys

from colorama import Fore, Style, init

init(autoreset=True)


def _encodable(text: str) -> bool:
    """Return True when the active stdout encoding can represent `text`.

    Windows consoles frequently run a legacy code page such as cp1252, which
    cannot encode the status glyphs below. Printing them there raises
    UnicodeEncodeError and the CLI exits 5 on an otherwise successful command.
    """
    encoding = getattr(sys.stdout, "encoding", None)

    if not encoding:
        return False

    try:
        text.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False

    return True


def glyph(preferred: str, fallback: str) -> str:
    """Pick `preferred` when the terminal can render it, else `fallback`.

    Resolved per call rather than at import time, so output follows the stream
    actually in use (including redirected or captured output).
    """
    return preferred if _encodable(preferred) else fallback


def success(msg: str):
    return f"{Fore.GREEN}{glyph('✔', 'OK')} {msg}{Style.RESET_ALL}"


def warning(msg: str):
    return f"{Fore.YELLOW}{glyph('⚠', '!')} {msg}{Style.RESET_ALL}"


def error(msg: str):
    return f"{Fore.RED}{glyph('✖', 'X')} {msg}{Style.RESET_ALL}"


def info(msg: str):
    return f"{Fore.CYAN}{msg}{Style.RESET_ALL}"
