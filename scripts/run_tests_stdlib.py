"""只用标准库跑单元测试（不依赖 pytest）。

运行：python scripts/run_tests_stdlib.py

它会发现 `tests/` 下所有 `test_*.py`，收集其中的 `test_*` 函数并逐个执行，
支持 `tmp_path` fixture（用临时目录代替），适合干净环境里没有 pytest 时兜底。

退出码：0 全部通过；1 有用例失败。
"""

from __future__ import annotations

import importlib.util
import inspect
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    sys.path.insert(0, str(ROOT))
    passed = 0
    failed: list = []
    for path in sorted(TESTS.glob("test_*.py")):
        module = _load_module(path)
        for name, func in sorted(vars(module).items()):
            if not name.startswith("test_"):
                continue
            if not callable(func):
                continue
            kwargs = {}
            params = inspect.signature(func).parameters
            if "tmp_path" in params:
                kwargs["tmp_path"] = Path(tempfile.mkdtemp(prefix="ip_eval_test_"))
            try:
                func(**kwargs)
                passed += 1
                print("PASS " + path.name + "::" + name)
            except Exception:
                failed.append((path.name, name, traceback.format_exc()))
                print("FAIL " + path.name + "::" + name)
    print("")
    print("passed: " + str(passed) + "  failed: " + str(len(failed)))
    for file_name, test_name, tb in failed:
        print("")
        print("=== " + file_name + "::" + test_name + " ===")
        print(tb)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

