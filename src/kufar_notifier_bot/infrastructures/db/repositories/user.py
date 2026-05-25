from dataclasses import dataclass
from datetime import UTC, datetime
from typing import final

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from kufar_notifier_bot.application.interfaces.repositories import (
    UserRepositoryProtocol,
)
from kufar_notifier_bot.domain.entities.user import UserEntity
from kufar_notifier_bot.infrastructures.db.exceptions import (
    RepositoryConflictError,
    RepositorySaveError,
)
from kufar_notifier_bot.infrastructures.db.mappers.user_db_mapper import UserDBMapper
from kufar_notifier_bot.infrastructures.db.models.user import UserModel


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UserRepositorySQLAlchemy(UserRepositoryProtocol):
    session: AsyncSession
    mapper: UserDBMapper

    async def get(self, user_id: int) -> UserEntity | None:
        try:
            stmt = select(UserModel).where(UserModel.id == user_id)
            result = await self.session.execute(stmt)
            model = result.scalar_one_or_none()
            return self.mapper.to_entity(model) if model else None
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to get user {user_id}: {e}") from e

    async def save(self, user: UserEntity) -> None:
        try:
            stmt = select(UserModel).where(UserModel.id == user.id)
            existing = (await self.session.execute(stmt)).scalar_one_or_none()
            if existing is None:
                self.session.add(self.mapper.to_model(user))
            else:
                self.mapper.update_model_from_entity(existing, user)
        except IntegrityError as e:
            raise RepositoryConflictError(
                f"Conflict while saving user {user.id}: {e}",
            ) from e
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to save user {user.id}: {e}") from e

    async def list_subscribers(self) -> list[UserEntity]:
        """Anyone with active access right now — paid OR trial."""
        try:
            now = datetime.now(UTC)
            stmt = select(UserModel).where(
                or_(
                    and_(
                        UserModel.subscription_paid_until.is_not(None),
                        UserModel.subscription_paid_until >= now,
                    ),
                    and_(
                        UserModel.trial_until.is_not(None),
                        UserModel.trial_until >= now,
                    ),
                ),
            )
            result = await self.session.execute(stmt)
            return [self.mapper.to_entity(m) for m in result.scalars().all()]
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to list subscribers: {e}") from e

    async def list_by_ids(self, ids: list[int]) -> list[UserEntity]:
        if not ids:
            return []
        try:
            stmt = select(UserModel).where(UserModel.id.in_(ids))
            result = await self.session.execute(stmt)
            return [self.mapper.to_entity(m) for m in result.scalars().all()]
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to list users by ids: {e}") from e

    async def list_active_user_ids(self, now: datetime) -> list[int]:
        try:
            stmt = select(UserModel.id).where(
                UserModel.is_blocked.is_(False),
                or_(
                    and_(
                        UserModel.subscription_paid_until.is_not(None),
                        UserModel.subscription_paid_until >= now,
                    ),
                    and_(
                        UserModel.trial_until.is_not(None),
                        UserModel.trial_until >= now,
                    ),
                ),
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to list active users: {e}") from e
