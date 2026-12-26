"""Render source excerpts as syntax-highlighted PNG 'screenshots' for the report."""
import hugepage_fix  # noqa: F401
import os
from pygments import highlight
from pygments.lexers import PythonLexer, YamlLexer, BashLexer
from pygments.formatters import ImageFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "figures", "code")
os.makedirs(OUT, exist_ok=True)
SHOTS = [  # (name, file, first line, last line)
    ("eligibility", "scheduler.py", 40, 54),
    ("laafns_score", "scheduler.py", 109, 160),
    ("feedback", "scheduler.py", 71, 90),
    ("detection", "detection.py", 6, 24),
    ("theft_injection", "data.py", 90, 117),
    ("serve", "fognet.py", 130, 185),
]
for name, f, a, b in SHOTS:
    lines = open(os.path.join(HERE, f)).read().splitlines()[a - 1:b]
    fmt = ImageFormatter(font_name="DejaVu Sans Mono", font_size=15, line_numbers=True, line_number_start=a,
                         style="friendly", image_pad=12, line_pad=2)
    open(os.path.join(OUT, name + ".png"), "wb").write(highlight("\n".join(lines), PythonLexer(), fmt))
EMU = os.path.join(HERE, "..", "emulation")
for name, f, lex, a, b in [("compose", "docker-compose.yml", YamlLexer(), 32, 38), ("entrypoint", "entrypoint.sh", BashLexer(), 1, 12)]:
    lines = open(os.path.join(EMU, f)).read().splitlines()[a - 1:b]
    fmt = ImageFormatter(font_name="DejaVu Sans Mono", font_size=15, line_numbers=True, line_number_start=a, style="friendly", image_pad=12, line_pad=2)
    open(os.path.join(OUT, name + ".png"), "wb").write(highlight("\n".join(lines), lex, fmt))
print(sorted(os.listdir(OUT)))
