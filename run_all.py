# Final project: run EVERY check in one command and save the evidence.
#
#   python run_all.py --user YOUR_USI_USERNAME
#   python run_all.py --user YOUR_USI_USERNAME --quick    (smaller measurement workloads)
#
# Runs, in order, each as a separate `python ...` process from this folder:
#   1. the original PA 1-10 checks (validate_bnf.py ... test_channels.py)
#   2. test_gc_integration.py (PA 9 interpreter hooks)
#   3. the source-file runs in examples/ (valid ones exit 0, invalid ones nonzero)
#   4. test_extended_parser.py (const extension)
#   5. test_negative_cases.py
#   6. measure.py
# Every command and its full output is written to results/test_output.txt.
# Exit status is 0 only if every step behaved as expected.

import os
import platform
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

PA_CHECKS = [
    ("PA 1 Grammar", ["validate_bnf.py", "usilang.bnf"], "ALL CHECKS PASSED -- PA01"),
    ("PA 2 Lexer", ["test_lexer.py"], "ALL CHECKS PASSED -- PA02"),
    ("PA 3 Parser", ["test_parser.py"], "ALL CHECKS PASSED -- PA03"),
    ("PA 4 Names", ["test_symtable.py"], "ALL CHECKS PASSED -- PA04"),
    ("PA 5 Scope", ["test_scope_resolver.py"], "ALL CHECKS PASSED -- PA05"),
    ("PA 6 Frames", ["test_frames.py"], "ACTIVATION_RECORD_VERIFIED"),
    ("PA 7 Parameters and closures", ["test_parameters.py"], "PARAMETER_BINDING_VERIFIED"),
    ("PA 8 Dispatch", ["test_dispatcher.py"], "VTABLE_DISPATCH_VERIFIED"),
    ("PA 9 Heap", ["test_gc.py"], "GC_HEAP_VERIFIED"),
    ("PA 10 Channels", ["test_channels.py"], "CHANNEL_SYNC_VERIFIED"),
    ("PA 9 interpreter hooks", ["test_gc_integration.py"], "GC_INTEGRATION_VERIFIED"),
]

# (example file, expected exit status, expected stdout for valid runs)
EXAMPLES = [
    ("examples/event.txt", 0, "attendees = 15"),
    ("examples/event_five.txt", 0, "attendees = 23"),
    ("examples/const_event.txt", 0, "attendees = 15"),
    ("examples/budget.txt", 0, "net = 215"),
    ("examples/bad_token.txt", 2, None),
    ("examples/bad_syntax.txt", 3, None),
    ("examples/bad_name.txt", 4, None),
    ("examples/zero_divide.txt", 5, None),
    ("examples/const_reassign.txt", 4, None),
    ("examples/const_no_init.txt", 3, None),
    ("examples/const_duplicate.txt", 4, None),
]


def run(args, stdin_text=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")  # same output decoding on Windows, macOS, Linux
    return subprocess.run([PY, *args], cwd=HERE, input=stdin_text, capture_output=True, text=True, encoding="utf-8", env=env)


def main(argv):
    user = None
    if "--user" in argv:
        i = argv.index("--user")
        user = argv[i + 1] if i + 1 < len(argv) else None
    if not user:
        user = input("Enter your USI username (used by the PA 1-5 checks): ").strip() or "student"
    quick = "--quick" in argv

    log = []
    summary = []

    def record(title, args, proc):
        log.append("=" * 78)
        log.append(f"$ python {' '.join(args)}")
        log.append(f"[{title}] exit status {proc.returncode}")
        log.append("-" * 78)
        log.append(proc.stdout.rstrip())
        if proc.stderr.strip():
            log.append("[stderr]")
            log.append(proc.stderr.rstrip())
        log.append("")

    log.append("USILang final project: full verification run")
    log.append(f"Folder: {HERE}")
    log.append(f"Python: {platform.python_implementation()} {platform.python_version()} ({sys.executable})")
    log.append(f"Platform: {platform.platform()}")
    log.append(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    log.append("")

    print("1. Original PA checks")
    for title, args, marker in PA_CHECKS:
        proc = run(args, stdin_text=user + "\n")
        ok = proc.returncode == 0 and marker in proc.stdout and "[FAIL]" not in proc.stdout
        summary.append((title, f"python {' '.join(args)}", ok))
        record(title, args, proc)
        print(f"   [{'PASS' if ok else 'FAIL'}] {title:<30} python {' '.join(args)}")

    print("\n2. Source files through the CLI")
    for path, status, expected in EXAMPLES:
        args = ["run_event.py", path]
        proc = run(args)
        ok = proc.returncode == status and (expected is None or proc.stdout.strip() == expected)
        if status != 0:
            ok = ok and proc.stderr.startswith("error [")
        shown = proc.stdout.strip() if status == 0 else proc.stderr.strip()
        summary.append((f"CLI {path}", f"python run_event.py {path}", ok))
        record(f"CLI {path} (expect exit {status})", args, proc)
        print(f"   [{'PASS' if ok else 'FAIL'}] {path:<28} exit {proc.returncode}  {shown}")

    print("\n3. Extension, negative, and measurement scripts")
    for title, args, marker in [
        ("Extension tests", ["test_extended_parser.py"], "EXTENDED_PARSER_VERIFIED"),
        ("Negative tests", ["test_negative_cases.py"], "NEGATIVE_CASES_VERIFIED"),
        ("Measurements", ["measure.py"] + (["--quick"] if quick else []), "Saved: results/measurements.md"),
    ]:
        proc = run(args)
        ok = proc.returncode == 0 and marker in proc.stdout
        summary.append((title, f"python {' '.join(args)}", ok))
        record(title, args, proc)
        print(f"   [{'PASS' if ok else 'FAIL'}] {title:<30} python {' '.join(args)}")

    passed = sum(ok for _, _, ok in summary)
    log.append("=" * 78)
    log.append(f"SUMMARY: {passed}/{len(summary)} steps passed")
    for title, cmd, ok in summary:
        log.append(f"  [{'PASS' if ok else 'FAIL'}] {title:<34} {cmd}")
    log.append(f"Finished: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out_path = os.path.join(HERE, "results", "test_output.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")

    print(f"\n{passed}/{len(summary)} steps passed. Full output saved to results/test_output.txt")
    if passed == len(summary):
        print("ALL_FINAL_CHECKS_PASSED")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
