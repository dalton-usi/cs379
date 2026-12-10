# PA 8: The VTable Dispatcher.
#
# - VTable maps method name -> method object (anything with PA 7's
#   Closure.call(args, caller_env) interface).
# - build_vtable copies the parent's entries, then overwrites only the
#   slots the class itself declares. Inherited slots hold the SAME object
#   as the parent's slot (no wrapping or copying).
# - USIObject carries its ACTUAL runtime class's VTable.
# - dispatch looks the method up in obj's own VTable (dynamic dispatch)
#   and invokes it through Closure.call with the receiver first.

from typing import Protocol


class MethodLike(Protocol):
    def call(self, args, caller_env):
        # PA 7 Closure-compatible call interface.
        pass


class ClassDecl:
    # Given: a minimal class declaration - just a name and its own (non-inherited) methods.

    __slots__ = ("name", "methods")

    def __init__(self, name, methods):
        self.name = name
        self.methods = methods  # methods declared on THIS class only


class MethodNotFoundError(AttributeError):
    # Raised when a method name is not in a class's VTable (including inherited slots).
    pass


class VTable:
    def __init__(self, entries, owning_class_name="?", parent=None):
        self.entries = dict(entries)
        self.owning_class_name = owning_class_name
        self.parent = parent  # the parent VTable, kept for inspection only

    def resolve(self, method_name):
        try:
            return self.entries[method_name]
        except KeyError:
            raise MethodNotFoundError(
                f"Undefined method '{method_name}' on class '{self.owning_class_name}' "
                f"(available: {', '.join(sorted(self.entries)) or 'none'})."
            ) from None

    def slots(self):
        # Slot layout in a stable order: inherited slots first (parent order),
        # then methods this class introduces.
        order = list(self.parent.slots()) if self.parent else []
        for name in self.entries:
            if name not in order:
                order.append(name)
        return order

    def __contains__(self, method_name):
        return method_name in self.entries


def build_vtable(class_node, parent_vtable=None):
    entries = dict(parent_vtable.entries) if parent_vtable is not None else {}
    for method_name, method in class_node.methods.items():
        entries[method_name] = method  # override or add only what this class declares
    return VTable(entries, class_node.name, parent_vtable)


class USIObject:
    def __init__(self, class_descriptor, fields):
        self.class_descriptor = class_descriptor  # this object's ACTUAL runtime VTable
        self.fields = dict(fields)

    @property
    def vtable(self):
        return self.class_descriptor

    @property
    def class_name(self):
        return self.class_descriptor.owning_class_name

    def get_child_handles(self):
        # PA 9: the heap handles this object's fields hold (for cascading decref).
        return [v for v in self.fields.values() if type(v).__name__ == "HeapRef"]

    def __repr__(self):
        return f"<{self.class_name} object {self.fields}>"


def dispatch(obj, method_name, args, caller_env):
    if not isinstance(obj, USIObject):
        raise TypeError(f"cannot call method '{method_name}' on non-object {obj!r}")
    method = obj.class_descriptor.resolve(method_name)  # runtime class, never a static type
    return method.call([obj, *args], caller_env)
