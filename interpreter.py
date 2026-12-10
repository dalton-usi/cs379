# Final project: the connected USILang pipeline.
#
#   source text --PA2 tokenize--> tokens --PA3 parse--> AST
#               --PA4 check_program--> name-checked AST (metadata Environment: name -> declaration line)
#               --execute (PA7 Cells, PA6 frame)--> runtime Environment (name -> Cell)
#
# Declaration metadata and runtime values are kept in SEPARATE Environments:
#   * the name-check Environment (PA 4) maps each name to its declaration line
#     and records which names are const;
#   * the runtime Environment maps each name to a PA 7 Cell.
# A declaration (let or const) creates a new Cell; an assignment updates the
# existing Cell in place through PA 7's assign_through.
#
# The program runs inside one PA 6 ActivationRecord ("<main>") pushed on a
# PA 6 CallStack, so the frame machinery is part of every run.

from dataclasses import dataclass

from frames import ActivationRecord, CallStack
from lexer import LexError, tokenize
from parameters import Cell, assign_through
from parser import Assignment, BinOp, ConstDeclaration, Declaration, Number, ParseError, Variable, parse
from symtable import Environment, SemanticError, check_program


class USILangRuntimeError(Exception):
    # A well-formed, name-checked program failed while running (e.g. divide by zero).
    pass


class ConstCell(Cell):
    # Extension: a Cell that refuses writes. The name checker already rejects
    # `x = ...` for a const x; this is the runtime backstop for code that
    # reaches a Cell through the Python APIs.
    __slots__ = ()


# Each error class is tied to the stage that raises it.
STAGES = {
    LexError: "lexer (PA 2)",
    ParseError: "parser (PA 3)",
    SemanticError: "name check (PA 4)",
    USILangRuntimeError: "evaluation (PA 7 runtime)",
}

# Distinct nonzero CLI exit statuses per stage (0 = success).
EXIT_CODES = {
    LexError: 2,
    ParseError: 3,
    SemanticError: 4,
    USILangRuntimeError: 5,
}


def stage_of(error):
    for cls, stage in STAGES.items():
        if isinstance(error, cls):
            return stage
    return "unknown"


def evaluate(node, env):
    # Integer arithmetic over PA 3 expression nodes. Variables are looked up
    # lexically (PA 4/5 static resolution) and their Cells dereferenced.
    if isinstance(node, Number):
        return node.value
    if isinstance(node, Variable):
        return env.resolve(node.name, node.line).value
    if isinstance(node, BinOp):
        if node.op == "neg":
            return -evaluate(node.left, env)
        left = evaluate(node.left, env)
        right = evaluate(node.right, env)
        if node.op == "+":
            return left + right
        if node.op == "-":
            return left - right
        if node.op == "*":
            return left * right
        if node.op == "/":
            if right == 0:
                raise USILangRuntimeError(f"Line {node.line}: division by zero ({left} / 0).")
            quotient = abs(left) // abs(right)  # integer division, truncating toward zero
            return quotient if (left >= 0) == (right >= 0) else -quotient
        raise USILangRuntimeError(f"Line {node.line}: unknown operator {node.op!r}.")
    raise USILangRuntimeError(f"cannot evaluate node {node!r}")


@dataclass
class RunResult:
    env: Environment  # runtime Environment: name -> Cell
    last_name: str  # target of the final statement (what the CLI prints)
    program: object  # the AST
    names: Environment  # name-check Environment: name -> declaration line

    def value(self, name):
        return self.env.resolve(name).value

    def values(self):
        return {name: cell.value for name, cell in self.env.local_names().items()}


def execute(program, call_stack=None):
    # Run a name-checked Program. Returns (runtime_env, last_assigned_name).
    runtime_env = Environment()
    stack = call_stack if call_stack is not None else CallStack()
    frame = ActivationRecord("<main>", {}, runtime_env, "program exit", None, None)
    stack.push(frame)
    last_name = None
    try:
        for stmt in program.statements:
            if isinstance(stmt, ConstDeclaration):
                runtime_env.define(stmt.name, ConstCell(evaluate(stmt.expr, runtime_env)))
            elif isinstance(stmt, Declaration):
                runtime_env.define(stmt.name, Cell(evaluate(stmt.expr, runtime_env)))
            elif isinstance(stmt, Assignment):
                value = evaluate(stmt.expr, runtime_env)
                if isinstance(runtime_env.resolve(stmt.name, stmt.line), ConstCell):
                    raise USILangRuntimeError(f"Line {stmt.line}: cannot assign to constant '{stmt.name}'.")
                assign_through(runtime_env, stmt.name, value)  # update the EXISTING Cell
            else:
                raise USILangRuntimeError(f"unknown statement {stmt!r}")
            last_name = stmt.name
    finally:
        stack.pop()
    return runtime_env, last_name


def run_source(source):
    # The whole pipeline. Raises LexError / ParseError / SemanticError /
    # USILangRuntimeError; each one names the line it found the problem on.
    tokens = tokenize(source)  # PA 2
    program = parse(tokens)  # PA 3
    names = check_program(program)  # PA 4 (metadata Environment)
    env, last_name = execute(program)  # PA 6 frame + PA 7 Cells
    return RunResult(env, last_name, program, names)


def run_file(path):
    with open(path, encoding="utf-8") as f:
        return run_source(f.read())
