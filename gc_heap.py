# PA 9: The Garbage Collector (reference counting).
#
# GCHeap stores {handle: [object, refcount]}. allocate() returns a new
# handle with refcount 1 (the creating reference). decref() frees an
# object when its count reaches 0 and cascades: every handle the freed
# object holds (get_child_handles()) is decref'd too, so a chain held
# only by itself is reclaimed by one top-level decref.
#
# Handles are HeapRef values: an int subclass. They behave exactly like
# ints (tests can compare, sort, and hash them), but the interpreter can
# tell a heap reference apart from a USILang number with isinstance.
#
# Cycles are NOT collected. Two objects that point at each other keep
# each other's count at 1 after every outside reference is gone. That is
# the documented limitation of pure reference counting; this file does not
# hide it with a mark-and-sweep pass.
#
# The heap is shared between threads in PA 10, so every operation holds a
# re-entrant lock.

import threading


class HeapRef(int):
    # A heap handle. An int subclass so it works anywhere a plain handle does.

    def __repr__(self):
        return f"HeapRef({int(self)})"


class HeapError(RuntimeError):
    pass


class HeapNode:
    # Given: a minimal heap object whose fields may hold OTHER handles
    # (ints). get_child_handles() is what GCHeap.decref's cascade calls
    # to find them - it must reflect the CURRENT field values, not a
    # snapshot taken at creation time.

    def __init__(self, **fields):
        self.fields = fields

    def get_child_handles(self):
        return [v for v in self.fields.values() if isinstance(v, int)]


class GCHeap:
    def __init__(self):
        self._objects = {}  # handle -> [object, refcount]
        self._next_handle = 1  # handles are never reused
        self._lock = threading.RLock()
        self.freed_log = []  # handles in the order they were freed (for traces)

    def allocate(self, obj):
        with self._lock:
            handle = HeapRef(self._next_handle)
            self._next_handle += 1
            self._objects[handle] = [obj, 1]
            return handle

    def _entry(self, handle):
        entry = self._objects.get(handle)
        if entry is None:
            raise HeapError(f"handle {int(handle)} is not alive (already freed or never allocated)")
        return entry

    def incref(self, handle):
        with self._lock:
            self._entry(handle)[1] += 1

    def decref(self, handle):
        with self._lock:
            # Iterative cascade (a work list) so long chains can't hit
            # Python's recursion limit.
            work = [handle]
            while work:
                h = work.pop()
                entry = self._entry(h)
                entry[1] -= 1
                if entry[1] == 0:
                    obj = entry[0]
                    del self._objects[h]
                    self.freed_log.append(int(h))
                    children = obj.get_child_handles() if hasattr(obj, "get_child_handles") else []
                    work.extend(reversed(children))

    def is_alive(self, handle):
        with self._lock:
            return handle in self._objects

    def live_count(self):
        with self._lock:
            return len(self._objects)

    def refcount(self, handle):
        with self._lock:
            entry = self._objects.get(handle)
            return entry[1] if entry else 0

    def get(self, handle):
        with self._lock:
            return self._entry(handle)[0]

    # ------------------------------------------------------------------
    # Interpreter hooks (Part B requirements 5 and 6)

    def store(self, cell, value, owned=False):
        # Write `value` into a variable Cell. A new handle gains a reference
        # (unless the caller is handing over a reference it already owns,
        # e.g. a fresh allocate()); the handle being overwritten loses one.
        # incref happens before decref so `x = x;` never frees x.
        with self._lock:
            if isinstance(value, HeapRef) and not owned:
                self.incref(value)
            old = cell.value
            cell.value = value
            if isinstance(old, HeapRef):
                self.decref(old)

    def write_field(self, obj, field, value, owned=False):
        # Same rule for an object field write (obj.field = value).
        with self._lock:
            if isinstance(value, HeapRef) and not owned:
                self.incref(value)
            old = obj.fields.get(field)
            obj.fields[field] = value
            if isinstance(old, HeapRef):
                self.decref(old)

    def release_frame(self, record):
        # Called when an ActivationRecord is popped: every handle its locals
        # own is dereferenced. Reference-mode parameters share the CALLER's
        # Cell, so the callee does not own them and they are skipped.
        borrowed = getattr(record, "reference_params", set())
        env = record.locals_env
        with self._lock:
            for name, cell in list(env._names.items()):
                if name in borrowed:
                    continue
                value = getattr(cell, "value", cell)
                if isinstance(value, HeapRef) and value in self._objects:
                    if hasattr(cell, "value"):
                        cell.value = None
                    self.decref(value)
