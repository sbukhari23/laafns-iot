import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import hugepage_fix  # noqa: E402,F401  (must precede numpy)
