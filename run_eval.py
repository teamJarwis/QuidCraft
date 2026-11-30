"""Windows-safe launcher for evaluate.py (which we do not modify).

The official harness splits "path:ClassName" at the FIRST colon, so a Windows path such as D:\\folder\\my_seller.py
breaks it. This launcher only fixes that split, then runs the unmodified evaluator with the same arguments:

    python run_eval.py --seller my_seller.py
"""
import re, sys, importlib.util
from pathlib import Path
import harness, evaluate


def load_class(spec, default):
    m = re.match(r"^(.*?)(?::([A-Za-z_]\w*))?$", spec)
    path, name = Path(m.group(1)).resolve(), m.group(2)
    sys.path.insert(0, str(path.parent))
    mod_spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(module)
    return getattr(module, name or default)


harness.load_class = evaluate.load_class = load_class
if __name__ == "__main__":
    evaluate.main()
