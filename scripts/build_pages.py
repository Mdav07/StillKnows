"""Build the static, view-only copy of the web app for GitHub Pages.

    python scripts/build_pages.py OUT_DIR

Copies web/app and web/brain, makes every path relative (Pages serves the site
under /StillKnows/), and swaps api.js for web/pages/api.js, which serves the
recorded sample in web/pages/recorded/ in place of the server.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(out: Path) -> None:
    if out.exists():
        for child in out.iterdir():
            if child.name == ".git":
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    shutil.copytree(ROOT / "web" / "app", out, dirs_exist_ok=True)
    shutil.copytree(ROOT / "web" / "brain", out / "brain", dirs_exist_ok=True)
    shutil.copy(ROOT / "web" / "pages" / "api.js", out / "api.js")
    shutil.copytree(ROOT / "web" / "pages" / "recorded", out / "recorded")
    (out / "demo.js").unlink()  # needs the server
    (out / ".nojekyll").write_text("", encoding="utf-8")
    for path in list(out.glob("*.js")) + list(out.glob("*.html")) + list(out.glob("*.css")):
        text = path.read_text(encoding="utf-8")
        # "/x" at the start of a quoted string or url(): root-absolute, so make it relative
        text = re.sub(r"""(["'(])/(?=[a-z])(?!/)""", r"\1./", text)
        path.write_text(text, encoding="utf-8", newline="\n")
    left = [p.name for p in out.glob("*.*") if p.suffix in {".js", ".html", ".css"}
            and re.search(r"""["'(]/(api|brain|fonts|shots)\b""", p.read_text(encoding="utf-8"))]
    if left:
        raise SystemExit(f"absolute paths left in: {left}")
    print(f"built {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
