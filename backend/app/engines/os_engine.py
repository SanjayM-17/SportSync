
import threading
from contextlib import contextmanager, ExitStack


class ResourceManager:
    """
    OS Resource Synchronization Engine.

    Features:
        1. Resource-specific reentrant mutex locks.
        2. Bounded semaphores.
        3. Thread-safe resource registry.
        4. Sorted lock acquisition to reduce deadlocks.
        5. Automatic lock release.
        6. Semaphore timeout handling.

    Important:
        Python locks synchronize threads inside one process.

        Database transactions and row-level locks are still
        required for synchronization across multiple processes.
    """

    def __init__(self):

        self._registry_lock = threading.Lock()
        self._resource_locks = {}
        self._semaphores = {}

    # ==========================================
    # GET OR CREATE MUTEX
    # ==========================================

    def get_mutex(self, resource_id):

        if (
            not isinstance(resource_id, str)
            or not resource_id.strip()
        ):
            raise ValueError(
                "Resource ID must be a non-empty string."
            )

        resource_id = resource_id.strip()

        with self._registry_lock:

            if resource_id not in self._resource_locks:
                self._resource_locks[resource_id] = (
                    threading.RLock()
                )

            return self._resource_locks[resource_id]

    # ==========================================
    # GET OR CREATE SEMAPHORE
    # ==========================================

    def get_semaphore(self, resource_id, capacity):

        if (
            not isinstance(resource_id, str)
            or not resource_id.strip()
        ):
            raise ValueError(
                "Resource ID must be a non-empty string."
            )

        if (
            not isinstance(capacity, int)
            or isinstance(capacity, bool)
            or capacity <= 0
        ):
            raise ValueError(
                "Semaphore capacity must be a positive integer."
            )

        resource_id = resource_id.strip()

        with self._registry_lock:

            if resource_id not in self._semaphores:
                self._semaphores[resource_id] = (
                    threading.BoundedSemaphore(capacity)
                )

            return self._semaphores[resource_id]

    # ==========================================
    # ACQUIRE MULTIPLE RESOURCE LOCKS
    # ==========================================

    @contextmanager
    def acquire_resources(
        self,
        resource_ids,
        owner=None
    ):

        thread_name = threading.current_thread().name
        label = owner or thread_name

        if resource_ids is None:
            raise ValueError(
                "Resource IDs cannot be None."
            )

        normalized_ids = []

        for resource_id in resource_ids:

            if (
                not isinstance(resource_id, str)
                or not resource_id.strip()
            ):
                raise ValueError(
                    "Every resource ID must be a non-empty string."
                )

            normalized_ids.append(resource_id.strip())

        # Remove duplicates and sort to reduce deadlock risk.
        sorted_ids = sorted(set(normalized_ids))

        locks = [
            (resource_id, self.get_mutex(resource_id))
            for resource_id in sorted_ids
        ]

        print(
            f"\n[OS LOCK] {label} -> REQUESTING RESOURCE LOCKS",
            flush=True
        )

        with ExitStack() as stack:

            for resource_id, lock in locks:

                print(
                    f"[OS LOCK] {label} -> WAITING FOR {resource_id}",
                    flush=True
                )

                stack.enter_context(lock)

                print(
                    f"[OS LOCK] {label} -> LOCK ACQUIRED: {resource_id}",
                    flush=True
                )

            try:
                yield

            finally:
                print(
                    f"[OS LOCK] {label} -> "
                    f"RESOURCE PROCESSING FINISHED",
                    flush=True
                )

        for resource_id in reversed(sorted_ids):

            print(
                f"[OS LOCK] {label} -> LOCK RELEASED: {resource_id}",
                flush=True
            )

    # ==========================================
    # ACQUIRE SEMAPHORE
    # ==========================================

    @contextmanager
    def acquire_semaphore(
        self,
        resource_id,
        capacity,
        timeout=None
    ):

        if timeout is not None:

            if (
                not isinstance(timeout, (int, float))
                or isinstance(timeout, bool)
                or timeout < 0
            ):
                raise ValueError(
                    "Semaphore timeout must be non-negative."
                )

        semaphore = self.get_semaphore(
            resource_id,
            capacity
        )

        thread_name = threading.current_thread().name

        print(
            f"[OS SEMAPHORE] {thread_name} -> "
            f"REQUESTING {resource_id}",
            flush=True
        )

        if timeout is None:
            acquired = semaphore.acquire()
        else:
            acquired = semaphore.acquire(timeout=timeout)

        if not acquired:

            print(
                f"[OS SEMAPHORE] {thread_name} -> "
                f"TIMEOUT: {resource_id}",
                flush=True
            )

            raise TimeoutError(
                f"Resource {resource_id} is currently unavailable."
            )

        print(
            f"[OS SEMAPHORE] {thread_name} -> "
            f"ACQUIRED {resource_id}",
            flush=True
        )

        try:
            yield

        finally:

            semaphore.release()

            print(
                f"[OS SEMAPHORE] {thread_name} -> "
                f"RELEASED {resource_id}",
                flush=True
            )


# ==========================================
# SHARED RESOURCE MANAGER
# ==========================================

resource_manager = ResourceManager()


def get_resource_manager():
    """
    Return the shared ResourceManager instance.
    """

    return resource_manager
