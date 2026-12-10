# Final project, Part B: tests for the `const` extension.
#
# Run:  python test_extended_parser.py
#
# Positive tests check the exact AST shape the parser builds for const
# programs, then run each valid program through the full pipeline (name
# check + evaluation) and check the computed result. Negative tests check
# that malformed const syntax is REJECTED by the parser; each one fails if
# the parser accepts the program.
#
# Also runnable with pytest (every test_* function is independent).

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

from interpreter import ConstCell, run_source
from lexer import tokenize
from parser import Assignment, BinOp, ConstDeclaration, Declaration, Number, ParseError, Program, Variable, parse


def parse_src(src):
    return parse(tokenize(src))


# ----------------------------------------------------------------- positive


def test_positive_simple_const_ast_and_value():
    src = "const k = 7;"
    ast = parse_src(src)
    assert ast == Program([ConstDeclaration("k", Number(7, 1), 1)]), ast
    result = run_source(src)
    assert result.value("k") == 7
    assert isinstance(result.env.resolve("k"), ConstCell), "a const must be stored in a ConstCell"


def test_positive_const_with_precedence_ast_and_value():
    src = "const k = 2 + 3 * 4;"
    ast = parse_src(src)
    expected = Program([
        ConstDeclaration("k", BinOp("+", Number(2, 1), BinOp("*", Number(3, 1), Number(4, 1), 1), 1), 1)
    ])
    assert ast == expected, ast
    assert run_source(src).value("k") == 14


def test_positive_const_used_by_let_and_assignment():
    # The event program, rewritten with consts. Expected attendees = 15.
    src = (
        "const SEATS = 4;\n"
        "const HOSTS = 2;\n"
        "let tables = 3;\n"
        "let attendees = HOSTS + tables * SEATS;\n"
        "attendees = attendees + 1;\n"
    )
    ast = parse_src(src)
    kinds = [type(s).__name__ for s in ast.statements]
    assert kinds == ["ConstDeclaration", "ConstDeclaration", "Declaration", "Declaration", "Assignment"], kinds
    assert ast.statements[3] == Declaration(
        "attendees",
        BinOp("+", Variable("HOSTS", 4), BinOp("*", Variable("tables", 4), Variable("SEATS", 4), 4), 4),
        4,
    )
    assert ast.statements[4] == Assignment("attendees", BinOp("+", Variable("attendees", 5), Number(1, 5), 5), 5)
    result = run_source(src)
    assert result.last_name == "attendees"
    assert result.value("attendees") == 15


def test_positive_const_with_unary_minus_and_parens():
    src = "const k = -(2 - 9) / 2;"
    ast = parse_src(src)
    assert ast.statements[0] == ConstDeclaration(
        "k", BinOp("/", BinOp("neg", BinOp("-", Number(2, 1), Number(9, 1), 1), None, 1), Number(2, 1), 1), 1
    )
    assert run_source(src).value("k") == 3  # 7 / 2 truncates to 3


def test_positive_const_saved_example_file():
    with open(os.path.join(HERE, "examples", "const_event.txt"), encoding="utf-8") as f:
        result = run_source(f.read())
    assert (result.last_name, result.value("attendees")) == ("attendees", 15)


# ----------------------------------------------------------------- negative


def expect_parse_error(src, must_mention):
    try:
        parse_src(src)
    except ParseError as err:
        assert must_mention in str(err), f"wrong diagnostic: {err}"
        return str(err)
    raise AssertionError(f"parser ACCEPTED malformed program: {src!r}")


def test_negative_const_missing_initializer():
    expect_parse_error("const k;", "expected '='")


def test_negative_const_missing_name():
    expect_parse_error("const = 5;", "an identifier after 'const'")


def test_negative_const_missing_semicolon():
    expect_parse_error("const k = 5", "';' to end the const declaration")


def test_negative_const_keyword_cannot_be_a_name():
    # `const` is reserved, so it can't be declared with let either.
    expect_parse_error("let const = 1;", "an identifier after 'let'")


TESTS = [
    test_positive_simple_const_ast_and_value,
    test_positive_const_with_precedence_ast_and_value,
    test_positive_const_used_by_let_and_assignment,
    test_positive_const_with_unary_minus_and_parens,
    test_positive_const_saved_example_file,
    test_negative_const_missing_initializer,
    test_negative_const_missing_name,
    test_negative_const_missing_semicolon,
    test_negative_const_keyword_cannot_be_a_name,
]


def main():
    print("Final project: const extension parser tests\n")
    failures = 0
    for test in TESTS:
        try:
            test()
            print(f"  [PASS] {test.__name__}")
        except Exception as err:  # report every failure, keep going
            failures += 1
            print(f"  [FAIL] {test.__name__}: {type(err).__name__}: {err}")
    positives = sum(t.__name__.startswith("test_positive") for t in TESTS)
    negatives = len(TESTS) - positives
    print(f"\n{len(TESTS) - failures}/{len(TESTS)} passed ({positives} positive, {negatives} negative)")
    if failures:
        return 1
    print("EXTENDED_PARSER_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
