"""In-memory SMS messaging system — a stand-in for Kafka/SQS that simulates the
same semantics so the rest of the system is written as if a real broker were
there.

What it simulates:
  * **Decoupling / responsiveness** — the HTTP endpoint enqueues and returns
    immediately (202); a background worker drains the queue and does the slow work
    (LLM call, DB writes), exactly like a real async pipeline.
  * **Idempotency / duplicate delivery** — SMS gateways can deliver the same
    message twice. Each job carries a dedup key (the provider message id); the
    queue drops a job whose key it has already seen. In production this set would
    be Redis (SETEX with a TTL); here it's an in-process set.
  * **At-least-once + retry** — if processing throws, the worker retries up to
    ``max_attempts`` before dropping the job (and logging it).

Swapping this for a real broker later means reimplementing ``SmsQueue`` /
``SmsWorker`` against it; producers and the processing handler don't change.
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlmodel import Session

logger = logging.getLogger(__name__)


@dataclass
class SmsJob:
    """A unit of work: one inbound SMS to process."""

    listing_id: int
    buyer_username: str
    text: str
    dedup_key: str
    attempts: int = field(default=0)


class SmsQueue:
    """Thread-safe FIFO with at-most-once *enqueue* via a dedup-key set."""

    def __init__(self) -> None:
        self._q: queue.Queue[SmsJob] = queue.Queue()
        self._seen: set[str] = set()
        self._lock = threading.Lock()

    def enqueue(self, job: SmsJob) -> bool:
        """Returns True if accepted, False if it's a duplicate delivery."""
        with self._lock:
            if job.dedup_key in self._seen:
                logger.info("Dropping duplicate SMS dedup_key=%s", job.dedup_key)
                return False
            self._seen.add(job.dedup_key)
        self._q.put(job)
        return True

    def get(self, timeout: float | None = None) -> SmsJob:
        return self._q.get(timeout=timeout)

    def depth(self) -> int:
        return self._q.qsize()


# Handler signature: given a fresh session and a job, process it.
SmsHandler = Callable[[Session, SmsJob], object]


class SmsWorker:
    """Drains an ``SmsQueue``, opening a fresh DB session per job. Runs as a daemon
    thread in the app; ``run_once`` lets tests drive it synchronously."""

    def __init__(
        self,
        sms_queue: SmsQueue,
        session_factory: Callable[[], Session],
        handler: SmsHandler,
        max_attempts: int = 3,
    ) -> None:
        self._queue = sms_queue
        self._session_factory = session_factory
        self._handler = handler
        self._max_attempts = max_attempts
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _process(self, job: SmsJob) -> None:
        try:
            with self._session_factory() as session:
                self._handler(session, job)
        except Exception:  # noqa: BLE001 - retry, then drop; never crash the loop
            job.attempts += 1
            if job.attempts < self._max_attempts:
                logger.warning(
                    "Processing failed (attempt %d/%d), requeueing dedup_key=%s",
                    job.attempts,
                    self._max_attempts,
                    job.dedup_key,
                )
                self._queue._q.put(job)
            else:
                logger.exception(
                    "Dropping job after %d attempts dedup_key=%s",
                    job.attempts,
                    job.dedup_key,
                )

    def run_once(self, timeout: float | None = 0.0) -> bool:
        """Process at most one job. Returns True if a job was handled."""
        try:
            job = self._queue.get(timeout=timeout)
        except queue.Empty:
            return False
        self._process(job)
        return True

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                job = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            self._process(job)

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._loop, name="sms-worker", daemon=True
        )
        self._thread.start()
        logger.info("SMS worker started")

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        logger.info("SMS worker stopped")


# --- Process-wide singleton queue ---------------------------------------------
# The producer (HTTP endpoint) and the worker share this one instance.
sms_queue = SmsQueue()
