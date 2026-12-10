# PA 7: The Parameter Simulator - starter.
#
# Complete bind_parameters, commit_value_result, and Closure below.
# Cell, evaluate(), and FunctionDecl are already provided - do not
# modify them. See the assignment, Part B, for the
# full requirements.
#
# Value-result binding has two steps: bind_parameters runs at call time
# and records each caller destination; commit_value_result runs after
# the simulated body and copies the final local values back in parameter
# order. The handout specifies both steps.
#
# Design note 2: variables are stored as Cell objects (a mutable box),
# not raw values, specifically so reference-mode parameters can share
# the exact same storage as the caller's variable - see Part A,
# Questions 1-2, for why "bind directly to the caller's slot" requires
# this instead of just copying a plain value.


from parser import BinOp, Number, Variable
from symtable import Environment


class Cell:
    # Given: a mutable box. Two names that share the SAME Cell are aliased.

    __slots__ = ("value",)

    def __init__(self, value):
        self.value = value


class FunctionDecl:
    # Given: a minimal function declaration - params and a single expr body.

    __slots__ = ("params", "body")

    def __init__(self, params, body):
        self.params = params
        self.body = body


def evaluate(node, env):
    # Given: evaluate a PA3 expression AST node against `env` (Cells are transparently dereferenced).
    if isinstance(node, Number):
        return node.value
    if isinstance(node, Variable):
        val = env.resolve(node.name)
        return val.value if isinstance(val, Cell) else val
    if isinstance(node, BinOp):
        if node.op == "neg":
            return -evaluate(node.left, env)
        left = evaluate(node.left, env)
        right = evaluate(node.right, env)
        return {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b}[node.op](left, right)
    raise ValueError(f"cannot evaluate node: {node!r}")


def assign_through(env, name, value):
    # Given: write `value` into whatever Cell `name` resolves to (mutates in place, does not rebind).
    cell = env.resolve(name)
    if not isinstance(cell, Cell):
        raise TypeError(f"'{name}' is not bound to a Cell -- did you forget to wrap it?")
    cell.value = value


# ---------------------------------------------------------------------------
# Student implementation below. Everything above this line is the provided
# starter code (Cell, FunctionDecl, evaluate, assign_through), unchanged.
# ---------------------------------------------------------------------------

from frames import ActivationRecord

VALID_MODES = ("value", "reference", "value-result")


class ArityError(TypeError):
    # A call supplied the wrong number of arguments.
    pass


def _is_handle(value):
    # PA 9 heap handles are HeapRef ints; plain ints are USILang numbers.
    return type(value).__name__ == "HeapRef"


def _caller_cell(caller_env, arg_node, mode, param_name):
    # Reference and value-result arguments need a writable destination,
    # so the argument must be a plain caller variable, not an expression.
    if not isinstance(arg_node, Variable):
        raise TypeError(
            f"{mode} parameter '{param_name}' needs a variable argument (a writable destination), "
            f"got {type(arg_node).__name__}"
        )
    cell = caller_env.resolve(arg_node.name)
    if not isinstance(cell, Cell):
        raise TypeError(f"caller variable '{arg_node.name}' is not bound to a Cell")
    return cell


def bind_parameters(param_specs, arg_nodes, caller_env, callee_record, heap=None):
    # Populate callee_record.locals_env according to each parameter's mode.
    #   value        -> a NEW callee Cell holding the evaluated argument
    #   reference    -> the caller's OWN Cell, shared (aliased) by the callee
    #   value-result -> a NEW callee Cell holding a copy; the caller's Cell
    #                   is remembered now and written back at return time
    # Optional `heap` (PA 9): a copied-in heap handle gains a reference.
    if len(param_specs) != len(arg_nodes):
        raise ArityError(
            f"{callee_record.function_name}() expects {len(param_specs)} argument(s), got {len(arg_nodes)}"
        )

    env = callee_record.locals_env
    pending = []
    reference_params = set()
    for (param_name, mode), arg_node in zip(param_specs, arg_nodes):
        if mode not in VALID_MODES:
            raise ValueError(f"unknown parameter mode {mode!r} for '{param_name}'")

        if mode == "value":
            value = evaluate(arg_node, caller_env)
            if heap is not None and _is_handle(value):
                heap.incref(value)
            env.define(param_name, Cell(value))
            callee_record.parameters[param_name] = value

        elif mode == "reference":
            cell = _caller_cell(caller_env, arg_node, mode, param_name)
            env.define(param_name, cell)  # same Cell object: writes are shared
            reference_params.add(param_name)
            callee_record.parameters[param_name] = f"&{arg_node.name}"

        else:  # value-result
            dest = _caller_cell(caller_env, arg_node, mode, param_name)
            if heap is not None and _is_handle(dest.value):
                heap.incref(dest.value)
            env.define(param_name, Cell(dest.value))
            pending.append((param_name, arg_node.name, dest))
            callee_record.parameters[param_name] = dest.value

    callee_record.pending_writeback = pending
    callee_record.reference_params = reference_params


def commit_value_result(callee_record, caller_env):
    # Copy each value-result parameter's FINAL local value back to the
    # caller destination recorded at call time, left to right in
    # parameter declaration order. Called once, after the body finishes.
    for param_name, _caller_name, dest_cell in getattr(callee_record, "pending_writeback", []):
        dest_cell.value = callee_record.locals_env._names[param_name].value
    callee_record.pending_writeback = []


class Closure:
    # A function value that carries the environment it was DEFINED in.
    # Calling it builds a fresh Environment whose parent is that defining
    # environment (the static link), never the caller's environment.

    def __init__(self, declaration, defining_env, name="<closure>", call_stack=None):
        self.declaration = declaration
        self.defining_env = defining_env
        self.name = name
        self.call_stack = call_stack  # optional PA 6 CallStack to push frames onto

    def call(self, args, caller_env):
        params = list(self.declaration.params)
        if len(args) != len(params):
            raise ArityError(f"{self.name}() expects {len(params)} argument(s), got {len(args)}")

        call_env = Environment(parent=self.defining_env)
        for param_name, value in zip(params, args):
            call_env.define(param_name, Cell(value))

        dynamic = None
        if self.call_stack is not None and len(self.call_stack):
            dynamic = self.call_stack.current()
        record = ActivationRecord(
            self.name, dict(zip(params, args)), call_env, "Closure.call", None, dynamic
        )
        if self.call_stack is not None:
            self.call_stack.push(record)
        try:
            body = self.declaration.body
            if callable(body):
                # A host-language body (used by PA 8 method tables, whose
                # methods return strings USILang expressions can't build).
                return body(call_env)
            return evaluate(body, call_env)
        finally:
            if self.call_stack is not None:
                self.call_stack.pop()
