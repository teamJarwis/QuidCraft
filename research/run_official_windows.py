"""Run the UNMODIFIED evaluate.py on Windows. harness.load_class splits "path:Class" on the first ':', which breaks
on drive letters (C:\\...). This wrapper only replaces that path split; scoring code is untouched."""
import importlib.util, os, sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
os.chdir(root)
sys.path.insert(0, str(root))
import harness


def load_class(spec, default):
    path, name = spec, ""
    head, sep, tail = spec.rpartition(":")
    if sep and tail and "\\" not in tail and "/" not in tail and not tail.endswith(".py"):
        path, name = head, tail
    path = Path(path).resolve()
    sys.path.insert(0, str(path.parent))
    mod_spec = importlib.util.spec_from_file_location(path.stem, str(path))
    module = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(module)
    return getattr(module, name or default)


harness.load_class = load_class
import evaluate
evaluate.load_class = load_class
sys.argv = ["evaluate.py"] + sys.argv[2:]
evaluate.main()
