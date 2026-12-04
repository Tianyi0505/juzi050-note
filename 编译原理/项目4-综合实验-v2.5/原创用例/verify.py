"""用 GCC + 配套 sylib-mini.c 验证原创 SysY 子集样例，保留原始输出证据。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIB = ROOT / "学生配套"
CASES = {
    "arith_bases": 5,
    "branch_loop": 0,
    "recursion_io": 0,
    "matrix_scope": 0,
    "float_mix": 0,
    "short_circuit": 0,
}


def normalize_newlines(data: bytes) -> bytes:
    """只折叠 Windows 文本模式产生的 CRLF，不忽略其他字节。"""
    return data.replace(b"\r\n", b"\n")


def main() -> int:
    compiler = subprocess.run(["gcc", "--version"], capture_output=True, check=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix="reference-", dir=HERE) as temporary:
        for name, exit_code in CASES.items():
            program = HERE / f"{name}.sy"
            executable = Path(temporary) / (name + (".exe" if sys.platform == "win32" else ""))
            build = subprocess.run(
                ["gcc", "-std=c11", "-O0", "-Wall", "-Wextra", "-Werror",
                 "-include", str(LIB / "sylib.h"), "-x", "c", str(program),
                 "-x", "c", str(LIB / "sylib-mini.c"), "-o", str(executable)],
                capture_output=True,
            )
            row = {"case": name, "expected_exit": exit_code, "compile_exit": build.returncode,
                   "compile_stderr": build.stderr.decode("utf-8", errors="replace")}
            if build.returncode == 0:
                result = subprocess.run([str(executable)], input=(HERE / f"{name}.in").read_bytes(),
                                        capture_output=True, timeout=10)
                expected = (HERE / f"{name}.out").read_bytes()
                row.update(actual_exit=result.returncode,
                           actual_stdout_raw_hex=result.stdout.hex(),
                           expected_stdout_hex=expected.hex(),
                           actual_stderr_raw_hex=result.stderr.hex(),
                           stdout_newline_normalized=normalize_newlines(result.stdout).decode("utf-8", errors="replace"),
                           passed=(normalize_newlines(result.stdout) == expected
                                   and result.returncode == exit_code and not result.stderr))
            else:
                row["passed"] = False
            rows.append(row)
            print(f"{'PASS' if row['passed'] else 'FAIL'} {name}: exit={row.get('actual_exit', 'compile failed')}")
    record = {"compiler": compiler.stdout.decode("utf-8", errors="replace").splitlines()[0],
              "platform": sys.platform, "library": "学生配套/sylib-mini.c", "cases": rows}
    (HERE / "verification.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(row["passed"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
