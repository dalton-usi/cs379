# PA 10: Channels.
#
# A bounded, synchronized FIFO channel for GCHeap handles.
#
# Synchronization: one lock shared by two condition variables,
#   not_full  - producers wait here while the buffer holds `capacity` items
#   not_empty - consumers wait here while the buffer is empty and open
# No polling or sleep loops: threads block in Condition.wait() and are woken
# by notify() when the state they wait on changes.
#
# Reference counting across threads:
#   put  - after confirming the channel is open AND has space, incref the
#          handle, then enqueue it. The channel owns that reference while
#          the value is buffered. The producer then releases its own
#          creator reference.
#   get  - dequeue and hand the channel's reference to the caller with no
#          count change. The caller decrefs it when done.
#   put on a closed channel raises RuntimeError without touching the count,
#   so the creator reference stays with the caller.
#   close - wakes every waiter. Buffered values still drain in FIFO order;
#           only an empty, closed channel returns Channel.CLOSED.

import collections
import sys
import threading
import time

from gc_heap import GCHeap

_CLOSED_SENTINEL = object()


class Channel:
    def __init__(self, capacity, heap):
        if capacity < 1:
            raise ValueError("channel capacity must be at least 1")
        self.capacity = capacity
        self.heap = heap
        self._buffer = collections.deque()
        self._lock = threading.Lock()
        self._not_full = threading.Condition(self._lock)
        self._not_empty = threading.Condition(self._lock)
        self._closed = False

    def put(self, value):
        with self._lock:
            while len(self._buffer) >= self.capacity and not self._closed:
                self._not_full.wait()
            if self._closed:
                raise RuntimeError("put() on a closed channel")
            self.heap.incref(value)  # the channel now owns a reference
            self._buffer.append(value)
            self._not_empty.notify()  # wake exactly one waiting consumer

    def get(self):
        with self._lock:
            while not self._buffer and not self._closed:
                self._not_empty.wait()
            if not self._buffer:
                return Channel.CLOSED  # closed and fully drained
            value = self._buffer.popleft()  # ownership transfers to the caller
            self._not_full.notify()  # wake exactly one waiting producer
            return value

    def close(self):
        with self._lock:
            self._closed = True
            self._not_full.notify_all()
            self._not_empty.notify_all()

    @property
    def closed(self):
        with self._lock:
            return self._closed

    def __len__(self):
        with self._lock:
            return len(self._buffer)

    CLOSED = _CLOSED_SENTINEL


def producer_consumer_driver(heap, values, channel, num_consumers=1):
    # One producer thread allocates + puts each value in `values` onto
    # `channel`, then closes it. `num_consumers` consumer threads pull
    # handles off, look up and record their value, then release their
    # transferred reference, exiting cleanly on the CLOSED sentinel.
    # Returns the list of delivered (handle, value) pairs.
    delivered = []
    delivered_lock = threading.Lock()

    def produce():
        try:
            for v in values:
                handle = heap.allocate(v)
                try:
                    channel.put(handle)
                finally:
                    heap.decref(handle)  # release the creator reference
        finally:
            channel.close()  # always signal completion, even on error

    def consume():
        while True:
            handle = channel.get()
            if handle is Channel.CLOSED:
                return
            value = heap._objects[handle][0]  # PA 9 stores [object, refcount]
            with delivered_lock:
                delivered.append((handle, value))
            heap.decref(handle)  # the consumer is done with its transferred reference

    producer_thread = threading.Thread(target=produce)
    consumer_threads = [threading.Thread(target=consume) for _ in range(num_consumers)]
    for t in [producer_thread] + consumer_threads:
        t.start()
    producer_thread.join()
    for t in consumer_threads:
        t.join(timeout=10.0)

    return delivered


def summing_driver(values, capacity=4, num_consumers=2):
    # Example driver: consumers sum the numeric values they receive.
    # Returns (total, delivered_count, live_handles_after).
    heap = GCHeap()
    channel = Channel(capacity, heap)
    delivered = producer_consumer_driver(heap, values, channel, num_consumers)
    total = sum(v for _, v in delivered)
    return total, len(delivered), heap.live_count()


def measure_throughput(message_count=20000, capacity=64, num_consumers=1):
    # Messages per second through a channel (used for the final-project report).
    heap = GCHeap()
    channel = Channel(capacity, heap)
    start = time.perf_counter()
    delivered = producer_consumer_driver(heap, list(range(message_count)), channel, num_consumers)
    elapsed = time.perf_counter() - start
    return {
        "capacity": capacity,
        "consumers": num_consumers,
        "messages": len(delivered),
        "seconds": elapsed,
        "messages_per_second": len(delivered) / elapsed if elapsed else float("inf"),
        "live_after": heap.live_count(),
    }


if __name__ == "__main__":
    total, count, live = summing_driver(list(range(1, 101)), capacity=4, num_consumers=3)
    print(f"summed {count} values through a capacity-4 channel with 3 consumers: total = {total}")
    print(f"live heap objects after the run: {live}")
    sys.exit(0 if (total, count, live) == (5050, 100, 0) else 1)
