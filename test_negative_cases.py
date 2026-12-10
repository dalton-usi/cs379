# Final project, Part C: negative tests for the combined language.
#
# Run:  python test_negative_cases.py
#
# Each case records the input, the error class we expect, and the STAGE
# that must reject it. A case FAILS if:
#   - the program/API call is accepted (no error raised), or
#   - a different error class is raised (rejected by the wrong stage), or
#   - the diagnostic text is missing the expected detail.
# Source programs go through the full pipeline (run_source). Errors the
# USILang grammar has no syntax for (wrong-arity calls, undefined methods)
# are exercised through the Python runtime APIs, as the assignment allows.
# The second half runs the saved bad_*.txt files through the CLI and checks
# the nonzero exit status for each stage.
#
# Also runnable with pytest.

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

from dispatcher import ClassDecl, MethodNotFoundError, USIObject, build_vtable, dispatch
from interpreter import ConstCell, USILangRuntimeError, execute, run_source, stage_of
from lexer import LexError
from parameters import ArityError, Cell, Closure, FunctionDecl, bind_parameters
from frames import ActivationRecord
from parser import Number, ParseError, parse
from lexer import tokenize
from symtable import Environment, SemanticError

# (case name, source program, expected error class, expected stage, text the message must contain)
SOURCE_CASES = [
    ("invalid token '@'", "let x = 5 @ 2;", LexError, "lexer (PA 2)", "unexpected character '@'"),
    ("invalid token '$' on line 2", "let x = 1;\nlet $y = 2;", LexError, "lexer (PA 2)", "Line 2"),
    ("malformed grammar: unclosed '('", "let x = (2 + 3;", ParseError, "parser (PA 3)", "expected RPAREN"),
    ("malformed grammar: missing '='", "let x 5;", ParseError, "parser (PA 3)", "expected '='"),
    ("malformed grammar: dangling operator", "let x = 1 + ;", ParseError, "parser (PA 3)", "expected an expression"),
    ("undeclared name", "let y = x + 1;", SemanticError, "name check (PA 4)", "undeclared variable 'x'"),
    ("assignment to undeclared name", "let a = 1;\nb = a;", SemanticError, "name check (PA 4)", "'b' (line 2)"),
    ("duplicate declaration", "let x = 1;\nlet x = 2;", SemanticError, "name check (PA 4)", "originally declared line 1"),
    ("division by zero", "let z = 0;\nlet q = 4 / z;", USILangRuntimeError, "evaluation (PA 7 runtime)", "division by zero"),
    # --- malformed extension (const) programs
    ("const without initializer", "const k;", ParseError, "parser (PA 3)", "a const must be initialized"),
    ("const without a name", "const = 3;", ParseError, "parser (PA 3)", "identifier after 'const'"),
    ("assignment to a const", "const k = 1;\nk = 2;", SemanticError, "name check (PA 4)", "Cannot assign to constant 'k'"),
    ("const redeclares a let name", "let k = 1;\nconst k = 2;", SemanticError, "name check (PA 4)", "Duplicate declaration of 'k'"),
    ("const used before it is declared", "let a = K + 1;\nconst K = 2;", SemanticError, "name check (PA 4)", "undeclared variable 'K'"),
]


def expect_rejection(action, error_class, must_contain):
    try:
        action()
    except error_class as err:
        assert must_contain in str(err), f"diagnostic {str(err)!r} does not mention {must_contain!r}"
        return err
    except Exception as err:  # rejected, but by the wrong stage
        raise AssertionError(f"expected {error_class.__name__}, got {type(err).__name__}: {err}")
    raise AssertionError(f"expected {error_class.__name__}, but it was ACCEPTED")


def check_source_case(name, src, error_class, stage, must_contain):
    err = expect_rejection(lambda: run_source(src), error_class, must_contain)
    assert stage_of(err) == stage, f"rejected by {stage_of(err)}, expected {stage}"
    return err


def test_source_cases():
    for case in SOURCE_CASES:
        check_source_case(*case)


# ------------------------------------------------- runtime-API cases (no source syntax)


def test_wrong_arity_closure_call():
    # PA 7: Closure.call with too few / too many arguments.
    add = Closure(FunctionDecl(["a", "b"], Number(0, 0)), Environment(), name="add")
    expect_rejection(lambda: add.call([1], Environment()), ArityError, "add() expects 2 argument(s), got 1")
    expect_rejection(lambda: add.call([1, 2, 3], Environment()), ArityError, "got 3")


def test_wrong_arity_bind_parameters():
    # PA 7: bind_parameters with fewer arguments than parameters.
    caller = Environment()
    caller.define("x", Cell(1))
    record = ActivationRecord("f", {}, Environment(parent=caller), "call f(x)", None, None)
    expect_rejection(
        lambda: bind_parameters([("a", "value"), ("b", "value")], [Number(1, 1)], caller, record),
        ArityError,
        "f() expects 2 argument(s), got 1",
    )


def test_undefined_method():
    # PA 8: dispatch of a method no class in the chain defines.
    speak = Closure(FunctionDecl(["self"], lambda env: "Woof"), Environment(), name="speak")
    animal = build_vtable(ClassDecl("Animal", {}))
    dog = build_vtable(ClassDecl("Dog", {"speak": speak}), animal)
    rex = USIObject(dog, {})
    assert dispatch(rex, "speak", [], Environment()) == "Woof"  # sanity: real methods still work
    expect_rejection(lambda: dispatch(rex, "fly", [], Environment()), MethodNotFoundError, "Undefined method 'fly' on class 'Dog'")
    expect_rejection(lambda: dispatch(USIObject(animal, {}), "speak", [], Environment()), MethodNotFoundError, "class 'Animal'")


def test_const_runtime_backstop():
    # Extension: even if a name check were skipped, the runtime refuses to write a const.
    program = parse(tokenize("const k = 1;\nk = 2;"))  # parses fine; check_program deliberately NOT run
    expect_rejection(lambda: execute(program), USILangRuntimeError, "cannot assign to constant 'k'")


# ------------------------------------------------------------- CLI exit statuses

CLI_CASES = [
    # (example file, expected exit status, text expected on stderr)
    ("bad_token.txt", 2, "error [lexer (PA 2)]"),
    ("bad_syntax.txt", 3, "error [parser (PA 3)]"),
    ("bad_name.txt", 4, "error [name check (PA 4)]"),
    ("zero_divide.txt", 5, "error [evaluation (PA 7 runtime)]"),
    ("const_reassign.txt", 4, "Cannot assign to constant"),
    ("const_no_init.txt", 3, "a const must be initialized"),
    ("const_duplicate.txt", 4, "Duplicate declaration"),
]


def run_cli(example):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "run_event.py"), os.path.join(HERE, "examples", example)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        cwd=HERE,
    )


def test_cli_rejections_exit_nonzero():
    for example, status, text in CLI_CASES:
        proc = run_cli(example)
        assert proc.returncode == status, f"{example}: exit {proc.returncode}, expected {status}; stderr={proc.stderr!r}"
        assert text in proc.stderr, f"{example}: stderr {proc.stderr!r} lacks {text!r}"
        assert proc.stdout == "", f"{example}: rejected program printed a result: {proc.stdout!r}"


def test_cli_valid_runs_exit_zero():
    # Control cases: valid files must still succeed, so the rejections above mean something.
    for example, expected in [("event.txt", "attendees = 15"), ("event_five.txt", "attendees = 23")]:
        proc = run_cli(example)
        assert proc.returncode == 0 and proc.stdout.strip() == expected, (example, proc.returncode, proc.stdout, proc.stderr)


TESTS = [
    test_source_cases,
    test_wrong_arity_closure_call,
    test_wrong_arity_bind_parameters,
    test_undefined_method,
    test_const_runtime_backstop,
    test_cli_rejections_exit_nonzero,
    test_cli_valid_runs_exit_zero,
]


def main():
    print("Final project: negative cases\n")
    print("Source programs through the full pipeline (expected stage -> actual diagnostic):")
    failures = 0
    for name, src, cls, stage, text in SOURCE_CASES:
        try:
            err = check_source_case(name, src, cls, stage, text)
            print(f"  [PASS] {name}: {cls.__name__} at {stage}\n         {err}")
        except AssertionError as e:
            failures += 1
            print(f"  [FAIL] {name}: {e}")

    print("\nRuntime-API, extension backstop, and CLI checks:")
    for test in TESTS[1:]:
        try:
            test()
            print(f"  [PASS] {test.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"  [FAIL] {test.__name__}: {e}")

    print("\nCLI exit statuses:")
    for example, status, _ in CLI_CASES:
        proc = run_cli(example)
        print(f"  examples/{example:<20} exit {proc.returncode} (expected {status})  {proc.stderr.strip()}")

    total = len(SOURCE_CASES) + len(TESTS) - 1
    print(f"\n{total - failures}/{total} passed")
    if failures:
        return 1
    print("NEGATIVE_CASES_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
