# PA 5: The Scope Resolver.
#
# resolve_name() extends PA 4's Environment (imported, not copied) with a
# second lookup strategy:
#
#   static  - follow the LEXICAL chain: current_env, then its .parent links.
#             The call stack is ignored. This is PA 4's Environment.resolve.
#   dynamic - follow the CALL STACK: the callee's own locals, then each
#             caller's OWN locals from most recent (index -1) to oldest
#             (index 0), then the global (outermost lexical) scope as the
#             final fallback. Lexical parents of callers are never climbed.

from symtable import Environment, SemanticError

VALID_MODES = ("static", "dynamic")


def _locals(env):
    # One scope's OWN bindings (no parent climbing). Works with any PA 4
    # Environment that keeps its table in `_names`.
    return env._names


def resolve_name(
    name,
    current_env,
    call_stack,
    mode,
):
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be 'static' or 'dynamic', got {mode!r}")

    if mode == "static":
        return current_env.resolve(name)

    # Dynamic: the running callee's own locals come first (it is the top of
    # the real runtime stack), then callers newest-first.
    if name in _locals(current_env):
        return _locals(current_env)[name]
    for caller_env in reversed(call_stack):
        if name in _locals(caller_env):
            return _locals(caller_env)[name]

    global_env = current_env
    while global_env.parent is not None:
        global_env = global_env.parent
    if name in _locals(global_env):
        return _locals(global_env)[name]
    raise SemanticError(
        f"Use of undeclared variable '{name}' (not found on the call stack or in the global scope)."
    )
