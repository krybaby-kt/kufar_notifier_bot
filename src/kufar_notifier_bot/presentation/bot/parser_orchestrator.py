import asyncio
from datetime import UTC, datetime
import random

from dishka import AsyncContainer, Scope
import structlog

from kufar_notifier_bot.application.interfaces.repositories import (
    UserRepositoryProtocol,
)
from kufar_notifier_bot.application.use_cases.list_tiers import ListTiersUseCase
from kufar_notifier_bot.application.use_cases.run_user_parser_cycle import (
    RunUserParserCycleUseCase,
)

logger = structlog.get_logger(__name__)

RECONCILE_INTERVAL_SECONDS = 30

FALLBACK_INTERVAL_SECONDS = 15


class _UserParserWorker:
    """Background task that parses one specific user's queries on a loop.

    The worker fires its own ``RunUserParserCycleUseCase`` and then
    sleeps for the user's current tier interval. Tier changes (admin
    edits, user upgrades) are picked up next iteration because the use
    case re-reads everything from the DB each call.

    The worker EXITS on its own when the user loses access (subscription
    expired, no trial, blocked) — the orchestrator's next reconcile will
    notice the gone task and not respawn it until access returns.
    """

    def __init__(
        self,
        *,
        user_id: int,
        container: AsyncContainer,
    ) -> None:
        self.user_id = user_id
        self._container = container

    async def run(self) -> None:
        await asyncio.sleep(random.uniform(0.0, 2.0))

        while True:
            interval = await self._tick()
            if interval is None:
                logger.info(
                    "user worker exiting — no active access",
                    user_id=self.user_id,
                )
                return
            await asyncio.sleep(interval)

    async def _tick(self) -> float | None:
        """One parse-and-decide-next-interval cycle. Returns sleep secs or None to exit."""
        try:
            async with self._container(scope=Scope.REQUEST) as req:
                cycle = await req.get(RunUserParserCycleUseCase)
                await cycle(user_id=self.user_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("user parser tick failed", user_id=self.user_id)

        try:
            return await self._read_interval()
        except Exception:
            logger.exception(
                "failed to read user interval — using fallback",
                user_id=self.user_id,
            )
            return float(FALLBACK_INTERVAL_SECONDS)

    async def _read_interval(self) -> float | None:
        """Look up the user's current effective tier and its parse interval.

        Returns ``None`` if the user lost access entirely (worker should exit).
        """
        now = datetime.now(UTC)
        async with self._container(scope=Scope.REQUEST) as req:
            users: UserRepositoryProtocol = await req.get(UserRepositoryProtocol)
            user = await users.get(self.user_id)
            if user is None or user.is_blocked:
                return None
            tier_name = user.effective_tier_name(now)
            if tier_name is None:
                return None
            list_tiers = await req.get(ListTiersUseCase)
            tiers = await list_tiers()
        tier = next((t for t in tiers if t.name == tier_name), None)
        if tier is None:
            return float(FALLBACK_INTERVAL_SECONDS)
        return float(tier.parse_interval_seconds)


class ParserOrchestrator:
    """Owns one ``_UserParserWorker`` per active user.

    Every ``RECONCILE_INTERVAL_SECONDS``:
      * pulls the current set of «active» user ids from the DB
      * spawns a worker for any user that doesn't have one
      * cancels workers whose user is no longer active (subscription
        expired, blocked, deleted)

    Workers may also exit on their own (see ``_UserParserWorker.run``);
    the next reconcile cleans up their entry in ``_workers``.
    """

    def __init__(self, *, container: AsyncContainer) -> None:
        self._container = container
        self._workers: dict[int, asyncio.Task[None]] = {}
        self._stopped = asyncio.Event()

    async def run(self) -> None:
        logger.info("parser orchestrator started")
        try:
            while not self._stopped.is_set():
                try:
                    await self._reconcile()
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("orchestrator reconcile failed")
                try:
                    await asyncio.wait_for(
                        self._stopped.wait(),
                        timeout=RECONCILE_INTERVAL_SECONDS,
                    )
                except TimeoutError:
                    pass
        finally:
            await self._cancel_all()

    def stop(self) -> None:
        self._stopped.set()

    async def _reconcile(self) -> None:
        now = datetime.now(UTC)
        async with self._container(scope=Scope.REQUEST) as req:
            users: UserRepositoryProtocol = await req.get(UserRepositoryProtocol)
            active_ids = set(await users.list_active_user_ids(now))

        finished = [uid for uid, t in self._workers.items() if t.done()]
        for uid in finished:
            del self._workers[uid]

        current = set(self._workers.keys())
        to_spawn = active_ids - current
        to_cancel = current - active_ids

        for uid in to_spawn:
            worker = _UserParserWorker(user_id=uid, container=self._container)
            self._workers[uid] = asyncio.create_task(
                worker.run(),
                name=f"user-parser-{uid}",
            )
            logger.info("spawned user worker", user_id=uid)

        for uid in to_cancel:
            task = self._workers.pop(uid)
            task.cancel()
            logger.info("cancelled user worker — no longer active", user_id=uid)

    async def _cancel_all(self) -> None:
        if not self._workers:
            return
        logger.info("cancelling all user workers", count=len(self._workers))
        for task in self._workers.values():
            task.cancel()
        await asyncio.gather(*self._workers.values(), return_exceptions=True)
        self._workers.clear()
