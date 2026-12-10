# PA 9: extra checks for the interpreter hooks (Part B requirements 5-7).
#
# Run: python test_gc_integration.py
# test_gc.py (the instructor harness) drives GCHeap by hand. This file shows
# the same heap wired into the earlier stages:
#   - variable assignment       -> GCHeap.store (incref new, decref old)
#   - parameter binding (PA 7)  -> bind_parameters(..., heap=heap)
#   - object field writes (PA 8)-> GCHeap.write_field
#   - frame pop (PA 6)          -> CallStack(heap=heap).pop() releases locals
#   - cascading decref through USIObject fields

import sys

from dispatcher import ClassDecl, USIObject, build_vtable
from frames import ActivationRecord, CallStack
from gc_heap import GCHeap, HeapRef
from parameters import Cell, bind_parameters
from parser import Variable
from symtable import Environment


def check(label, condition, failures):
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}")
    if not condition:
        failures.append(label)


def main():
    failures = []
    heap = GCHeap()
    node_vt = build_vtable(ClassDecl("Node", {}))

    print("Variable assignment hook (Part A Q1 trace through Cells)...\n")
    globals_env = Environment()
    a, b, c = Cell(None), Cell(None), Cell(None)
    globals_env.define("a", a)
    globals_env.define("b", b)
    globals_env.define("c", c)
    d1 = heap.allocate(USIObject(node_vt, {}))
    heap.store(a, d1, owned=True)          # let a = Dog();  (creator ref handed to a)
    heap.store(b, a.value)                 # let b = a;
    check("let b = a; -> D1 refcount 2", heap.refcount(d1) == 2, failures)
    d2 = heap.allocate(USIObject(node_vt, {}))
    heap.store(c, d2, owned=True)          # let c = Dog();
    heap.store(b, c.value)                 # b = c;
    check("b = c; -> D1 refcount 1, D2 refcount 2", (heap.refcount(d1), heap.refcount(d2)) == (1, 2), failures)
    heap.store(a, None)                    # a = null;
    check("a = null; -> D1 freed", not heap.is_alive(d1), failures)
    heap.store(c, c.value)                 # c = c; must not free D2
    check("self-assignment c = c; keeps D2 alive", heap.is_alive(d2), failures)

    print("\nField writes and cascading decref through USIObject...\n")
    heap2 = GCHeap()
    tail = heap2.allocate(USIObject(node_vt, {}))
    mid_obj = USIObject(node_vt, {})
    mid = heap2.allocate(mid_obj)
    heap2.write_field(mid_obj, "next", tail, owned=True)
    head_obj = USIObject(node_vt, {})
    head = heap2.allocate(head_obj)
    heap2.write_field(head_obj, "next", mid, owned=True)
    heap2.decref(head)
    check("one decref on the head frees the whole 3-object chain", heap2.live_count() == 0, failures)

    print("\nParameter binding and frame pop (PA 6/PA 7 hooks)...\n")
    heap3 = GCHeap()
    stack = CallStack(heap=heap3)
    caller = Environment()
    obj = heap3.allocate(USIObject(node_vt, {}))
    caller.define("o", Cell(obj))          # caller owns the creator reference
    caller.define("p", Cell(obj))
    heap3.incref(obj)                      # p is a second owner
    record = ActivationRecord("f", {}, Environment(parent=caller), "call f(o, p)", None, None)
    bind_parameters([("x", "value"), ("y", "reference")], [Variable("o", 0), Variable("p", 0)], caller, record, heap=heap3)
    stack.push(record)
    check("value parameter adds a reference (refcount 3)", heap3.refcount(obj) == 3, failures)
    stack.pop()
    check("popping the frame releases only the value parameter (refcount back to 2)", heap3.refcount(obj) == 2, failures)
    check("the caller's reference-mode variable is untouched", caller.resolve("p").value == obj, failures)

    print("\nCycle is reported, not hidden...\n")
    heap4 = GCHeap()
    n1_obj, n2_obj = USIObject(node_vt, {}), USIObject(node_vt, {})
    n1, n2 = heap4.allocate(n1_obj), heap4.allocate(n2_obj)
    heap4.write_field(n1_obj, "next", n2)
    heap4.write_field(n2_obj, "prev", n1)
    heap4.decref(n1)
    heap4.decref(n2)
    check("cycle survives with refcounts (1, 1): the documented refcounting leak",
          heap4.live_count() == 2 and (heap4.refcount(n1), heap4.refcount(n2)) == (1, 1), failures)

    print()
    if failures:
        print(f"{len(failures)} check(s) failed.")
        return 1
    print("GC_INTEGRATION_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
