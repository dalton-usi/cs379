# PA 4: The USILang Symbol Table (final-project version: enforces const).
#
# Environment is one lexical scope: its own name table plus a parent
# pointer. PA 4 only ever uses a single global scope, but the parent
# chain is here from the start so PA 5 (scope resolution) and PA 6/7
# (frames, closures) can nest scopes without rewriting this class.
#
# The table maps name -> whatever the current stage binds names to:
#   PA 4/5/6: the declaration line (int)
#   PA 7+:    a Cell (mutable runtime box)
# define() and resolve() store and return that value unchanged.

from parser import Assignment, BinOp, ConstDeclaration, Declaration, Number, Program, Variable


class SemanticError(Exception):
    pass


class Environment:
    def __init__(self, parent=None):
        self.parent = parent
        self._names = {}  # name -> declaration line (or Cell), THIS scope only
        self._consts = set()  # extension: names in THIS scope declared with `const`

    def define(self, name, line):
        # Store in THIS scope only. Shadowing a parent's name is allowed;
        # redeclaring in the same scope is a SemanticError.
        if name in self._names:
            original = self._names[name]
            if isinstance(original, int) and not isinstance(original, bool):
                raise SemanticError(
                    f"Duplicate declaration of '{name}' (line {line}; originally declared line {original})."
                )
            raise SemanticError(f"Duplicate declaration of '{name}' in the same scope.")
        self._names[name] = line

    def resolve(self, name, line=None):
        # Look here first, then climb parent links to the outermost scope.
        env = self
        while env is not None:
            if name in env._names:
                return env._names[name]
            env = env.parent
        where = f" (line {line})" if line is not None else ""
        raise SemanticError(f"Use of undeclared variable '{name}'{where}.")

    def define_const(self, name, line):
        # Extension: a const is an ordinary declaration plus a "read-only" mark.
        self.define(name, line)
        self._consts.add(name)

    def declaring_scope(self, name):
        # The Environment whose own table holds `name` (lexical lookup), or None.
        env = self
        while env is not None:
            if name in env._names:
                return env
            env = env.parent
        return None

    def is_const(self, name):
        env = self.declaring_scope(name)
        return env is not None and name in getattr(env, "_consts", ())

    # --- helpers used by later stages (PA 5 dynamic lookup, PA 9 frame release)

    def has_local(self, name):
        return name in self._names

    def lookup_local(self, name):
        return self._names[name]

    def local_names(self):
        return dict(self._names)

    def outermost(self):
        env = self
        while env.parent is not None:
            env = env.parent
        return env


def _check_expr(node, env):
    # Resolve every Variable reference inside an expression, left to right.
    if isinstance(node, Number) or node is None:
        return
    if isinstance(node, Variable):
        env.resolve(node.name, node.line)
        return
    if isinstance(node, BinOp):
        _check_expr(node.left, env)
        _check_expr(node.right, env)
        return
    raise SemanticError(f"Unknown expression node {type(node).__name__}.")


def check_statement(stmt, env):
    if isinstance(stmt, Declaration):
        # Right-hand side first, so `let x = x;` is use-before-declaration.
        _check_expr(stmt.expr, env)
        env.define(stmt.name, stmt.line)
    elif isinstance(stmt, ConstDeclaration):
        _check_expr(stmt.expr, env)
        env.define_const(stmt.name, stmt.line)
    elif isinstance(stmt, Assignment):
        original_line = env.resolve(stmt.name, stmt.line)
        if env.is_const(stmt.name):
            raise SemanticError(
                f"Cannot assign to constant '{stmt.name}' (line {stmt.line}; declared const on line {original_line})."
            )
        _check_expr(stmt.expr, env)
    else:
        raise SemanticError(f"Unknown statement node {type(stmt).__name__}.")


def check_program(ast, env=None):
    # Walk statements in program order; the first error stops the walk.
    env = env if env is not None else Environment()
    for stmt in ast.statements:
        check_statement(stmt, env)
    return env
