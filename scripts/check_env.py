"""P01 环境检查：展示真实解释器，核对锁定依赖并实际导入核心库。"""

import argparse
from importlib import metadata
import json
import platform
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def runtime_errors(version, bits, isolated):
    """双方统一 Python 3.12、64 位和独立虚拟环境。"""
    errors = []
    if tuple(version[:2]) != (3, 12):
        errors.append("请使用 Python 3.12.x")
    if bits != 64:
        errors.append("请使用 64 位解释器")
    if not isolated:
        errors.append("请直接调用项目 .venv 内的 Python")
    return errors


def read_pins(path):
    """本项目仅接受 name==version，拒绝遗漏版本和重复依赖。"""
    pins = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split("==")
        if len(parts) != 2 or not all(part.strip() for part in parts):
            raise ValueError(f"依赖未精确锁定：{line}")
        name, version = (part.strip() for part in parts)
        name = name.lower().replace("_", "-")
        if name in pins:
            raise ValueError(f"重复依赖：{name}")
        pins[name] = version
    if not pins:
        raise ValueError("依赖文件为空")
    return pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="可选：保存 JSON 检查记录")
    args = parser.parse_args()
    bits = struct.calcsize("P") * 8
    errors = runtime_errors(sys.version_info, bits, sys.prefix != sys.base_prefix)
    report = {
        "python": platform.python_version(), "executable": sys.executable,
        "platform": platform.platform(), "bits": bits,
        "venv": sys.prefix, "packages": {}, "imports": {}, "errors": errors,
    }
    try:
        pins = read_pins(ROOT / "requirements.txt")
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        pins = {}
    for name, expected in pins.items():
        try:
            actual = metadata.version(name)
        except metadata.PackageNotFoundError:
            actual = None
        report["packages"][name] = {"expected": expected, "actual": actual}
        if actual != expected:
            errors.append(f"{name}: 需要 {expected}，实际 {actual}")
    for name in ("numpy", "pandas", "matplotlib"):
        try:
            # 子进程导入：即使本地二进制库崩溃，主检查仍能保存失败原因。
            probe = subprocess.run(
                [sys.executable, "-c", "import importlib,sys; print(importlib.import_module(sys.argv[1]).__file__)", name],
                capture_output=True, text=True, timeout=30,
            )
            if probe.returncode:
                errors.append(f"{name} 导入失败，退出码 {probe.returncode}：{probe.stderr[-500:]}")
            else:
                report["imports"][name] = probe.stdout.strip()
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"{name} 导入失败：{type(exc).__name__}: {exc}")
    report["status"] = "PASS" if not errors else "FAIL"
    content = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content + "\n", encoding="utf-8")
    print(content)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
