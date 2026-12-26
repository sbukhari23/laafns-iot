"""Render source excerpts as syntax-highlighted PNG 'screenshots' for the report."""
import hugepage_fix  # noqa: F401
import os
from pygments import highlight
from pygments.lexers import PythonLexer, YamlLexer, BashLexer
from pygments.formatters import ImageFormatter
from pygments.formatters.img import FontNotFound

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "figures", "code")
os.makedirs(OUT, exist_ok=True)
SHOTS = [  # (name, file, first line, last line)
    ("eligibility", "scheduler.py", 42, 51),
    ("laafns_score", "scheduler.py", 111, 152),
    ("feedback", "scheduler.py", 73, 87),
    ("detection", "detection.py", 6, 22),
    ("theft_injection", "data.py", 90, 115),
    ("serve", "fognet.py", 131, 181),
]
# DejaVu is not installed on Windows by default
for FONT in ("DejaVu Sans Mono", "Consolas", "Courier New"):
    try:
        ImageFormatter(font_name=FONT)
        break
    except FontNotFound:
        continue
for name, f, a, b in SHOTS:
    lines = open(os.path.join(HERE, f)).read().splitlines()[a - 1:b]
    fmt = ImageFormatter(font_name=FONT, font_size=15, line_numbers=True, line_number_start=a,
                         style="friendly", image_pad=12, line_pad=2)
    open(os.path.join(OUT, name + ".png"), "wb").write(highlight("\n".join(lines), PythonLexer(), fmt))
EMU = os.path.join(HERE, "..", "emulation")
for name, f, lex, a, b in [("compose", "docker-compose.yml", YamlLexer(), 32, 37), ("entrypoint", "entrypoint.sh", BashLexer(), 1, 11)]:
    lines = open(os.path.join(EMU, f)).read().splitlines()[a - 1:b]
    fmt = ImageFormatter(font_name=FONT, font_size=15, line_numbers=True, line_number_start=a, style="friendly", image_pad=12, line_pad=2)
    open(os.path.join(OUT, name + ".png"), "wb").write(highlight("\n".join(lines), lex, fmt))
print(sorted(os.listdir(OUT)))
