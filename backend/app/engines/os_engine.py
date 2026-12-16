
import threading
from contextlib import contextmanager, ExitStack


class ResourceManager:
    """
    OS resource synchronization engine.

    Uses resource-specific mutex locks and semaphores.
    Database row locks provide cross-process synchronization.
    """

    def __init__(self):
        self._registry_lock = threading.Lock()
        self._resource_locks = {}
        self._semaphores = {}

    def get_mutex(self, resource_id):
        """Get or create a mutex for a resource."""

        with self._registry_lock:
            if resource_id not in self._resource_locks:
                self._resource_locks[resource_id] = threading.RLock()

            return self._resource_locks[resource_id]

    def get_semaphore(self, resource_id, capacity):
        """Get or create a semaphore for a resource."""

        if capacity <= 0:
            raise ValueError("Semaphore capacity must be positive.")

        with self._registry_lock:
            if resource_id not in self._semaphores:
                self._semaphores[resource_id] = (
                    threading.BoundedSemaphore(capacity)
                )

            return self._semaphores[resource_id]

    @contextmanager
    def acquire_resources(self, resource_ids, owner=None):
        """
        Acquire resource-specific mutex locks.

        Displays the owner, waiting, acquisition and release.
        """

        thread_name = threading.current_thread().name
        label = owner or thread_name

        locks = [
            (resource_id, self.get_mutex(resource_id))
            for resource_id in sorted(set(resource_ids))
        ]

        acquired_resources = []

        print(
            f"\n[OS LOCK] {label} -> REQUESTING LOCK",
            flush=True
        )

        with ExitStack() as stack:

            for resource_id, lock in locks:

                print(
                    f"[OS LOCK] {label} -> WAITING FOR {resource_id}",
                    flush=True
                )

                stack.enter_context(lock)
                acquired_resources.append(resource_id)

                print(
                    f"[OS LOCK] {label} -> LOCK ACQUIRED: {resource_id}",
                    flush=True
                )

            try:
                yield

            finally:
                print(
                    f"[OS LOCK] {label} -> BOOKING PROCESSING FINISHED",
                    flush=True
                )

        for resource_id in reversed(acquired_resources):
            print(
                f"[OS LOCK] {label} -> LOCK RELEASED: {resource_id}",
                flush=True
            )

    @contextmanager
    def acquire_semaphore(self, resource_id, capacity, timeout=None):
        """Temporarily acquire a limited resource."""

        semaphore = self.get_semaphore(resource_id, capacity)
        thread_name = threading.current_thread().name

        print(
            f"[OS SEMAPHORE] {thread_name} -> REQUESTING {resource_id}",
            flush=True
        )

        acquired = semaphore.acquire(timeout=timeout)

        if not acquired:
            raise TimeoutError(
                f"Resource {resource_id} is currently unavailable."
            )

        print(
            f"[OS SEMAPHORE] {thread_name} -> ACQUIRED {resource_id}",
            flush=True
        )

        try:
            yield

        finally:
            semaphore.release()

            print(
                f"[OS SEMAPHORE] {thread_name} -> RELEASED {resource_id}",
                flush=True
            )


# Shared resource manager
resource_manager = ResourceManager()


def get_resource_manager():
    """Return the shared resource manager."""

    return resource_manager
