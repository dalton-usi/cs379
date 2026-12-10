# PA 6: The Activation Record.
#
# ActivationRecord is one call frame: the function name, its parameters,
# its local scope (a PA 4/5 Environment, not a new storage scheme), where
# it returns to, and two links:
#   static_link  - the frame of the scope where the function was DEFINED
#                  (used for lexical lookup of free variables)
#   dynamic_link - the frame of the CALLER (used to return, and by dynamic
#                  scoping)
#
# CallStack is a LIFO of records. trace() lists frames bottom-to-top.
#
# PA 9 hook: if a CallStack is created with a heap, pop() asks the heap to
# release every heap handle the popped frame's locals own. Going out of
# scope is a real dereference event.

from symtable import Environment


class ActivationRecord:
    def __init__(
        self,
        function_name,
        parameters,
        locals_env,
        return_address,
        static_link,
        dynamic_link,
    ):
        self.function_name = function_name
        self.parameters = parameters
        self.locals_env = locals_env
        self.return_address = return_address
        self.static_link = static_link
        self.dynamic_link = dynamic_link

    def describe(self):
        params = ", ".join(f"{k}={v!r}" for k, v in self.parameters.items())
        static = self.static_link.function_name if self.static_link else "None"
        dynamic = self.dynamic_link.function_name if self.dynamic_link else "None"
        return (
            f"{self.function_name}({params}) "
            f"[return -> {self.return_address}; static -> {static}; dynamic -> {dynamic}]"
        )

    def __repr__(self):
        return f"ActivationRecord({self.describe()})"


class StackOverflowError(RuntimeError):
    pass


class CallStack:
    def __init__(self, heap=None, max_depth=None):
        self._frames = []
        self.heap = heap  # optional PA 9 GCHeap
        self.max_depth = max_depth  # optional: model a fixed-size stack

    def push(self, record):
        if self.max_depth is not None and len(self._frames) >= self.max_depth:
            raise StackOverflowError(
                f"Stack overflow: cannot push {record.function_name}, depth limit {self.max_depth} reached."
            )
        self._frames.append(record)

    def pop(self):
        if not self._frames:
            raise IndexError("pop from an empty CallStack")
        record = self._frames.pop()
        if self.heap is not None:
            self.heap.release_frame(record)
        return record

    def current(self):
        if not self._frames:
            raise IndexError("current() on an empty CallStack")
        return self._frames[-1]

    def depth(self):
        return len(self._frames)

    def __len__(self):
        return len(self._frames)

    def trace(self):
        # Bottom of the stack (oldest call) first.
        return [f"#{i} {record.describe()}" for i, record in enumerate(self._frames)]
