"""LinguaPop başlatma noktası."""

from __future__ import annotations

import sys


def main() -> int:
    try:
        from linguapop.ui.app import main as run_app
    except ImportError as exc:
        print(
            "PySide6 bulunamadı. Lütfen önce kurulumu yapın:\n"
            "  pip install -r requirements.txt\n"
            f"Ayrıntı: {exc}",
            file=sys.stderr,
        )
        return 1
    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
