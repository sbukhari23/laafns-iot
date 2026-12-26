"""Import this BEFORE numpy.

On the development machine (Linux 7.0 kernel, THP=madvise) numpy's hugepage
madvise() on large arrays silently corrupted memory (random garbage in 10 MB
arrays after other work had run in the process). Turning it off removes the
problem; it has no effect on results elsewhere.
"""
import os
os.environ.setdefault("NUMPY_MADVISE_HUGEPAGE", "0")
