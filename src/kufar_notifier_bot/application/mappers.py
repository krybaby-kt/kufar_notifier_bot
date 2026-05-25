from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.kufar_item import KufarItemDTO
from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.dtos.tier import TierDTO
from kufar_notifier_bot.application.dtos.user import UserDTO, UserStatusDTO
from kufar_notifier_bot.application.interfaces.mappers import (
    DtoKufarItemMapperProtocol,
    DtoQueryMapperProtocol,
    DtoTierMapperProtocol,
    DtoUserMapperProtocol,
)
from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity
from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.domain.entities.tier import TierEntity
from kufar_notifier_bot.domain.entities.user import UserEntity
from kufar_notifier_bot.domain.value_objects.user_status import UserStatus


@final
@dataclass(frozen=True, slots=True)
class UserMapper(DtoUserMapperProtocol):
    def to_dto(self, entity: UserEntity) -> UserDTO:
        return UserDTO(
            id=entity.id,
            username=entity.username,
            status=UserStatusDTO(value=entity.status.value),  # type: ignore[arg-type]
            is_blocked=entity.is_blocked,
            subscription_tier=entity.subscription_tier,
            subscription_paid_until=entity.subscription_paid_until,
            trial_until=entity.trial_until,
            updated_at=entity.updated_at,
            created_at=entity.created_at,
        )

    def to_entity(self, dto: UserDTO) -> UserEntity:
        return UserEntity(
            id=dto.id,
            username=dto.username,
            status=UserStatus(value=dto.status.value),
            is_blocked=dto.is_blocked,
            subscription_tier=dto.subscription_tier,
            subscription_paid_until=dto.subscription_paid_until,
            trial_until=dto.trial_until,
            updated_at=dto.updated_at,
            created_at=dto.created_at,
        )


@final
@dataclass(frozen=True, slots=True)
class QueryMapper(DtoQueryMapperProtocol):
    def to_dto(self, entity: QueryEntity) -> QueryDTO:
        return QueryDTO(
            id=entity.id,
            user_id=entity.user_id,
            query=entity.query,
            category_id=entity.category_id,
            category_label=entity.category_label,
            price_min_byn=entity.price_min_byn,
            price_max_byn=entity.price_max_byn,
            region_filter=entity.region_filter,
            geo_label=entity.geo_label,
            title_only=entity.title_only,
            is_active=entity.is_active,
            last_parsed_at=entity.last_parsed_at,
            created_at=entity.created_at,
        )

    def to_entity(self, dto: QueryDTO) -> QueryEntity:
        return QueryEntity(
            id=dto.id,
            user_id=dto.user_id,
            query=dto.query,
            category_id=dto.category_id,
            category_label=dto.category_label,
            price_min_byn=dto.price_min_byn,
            price_max_byn=dto.price_max_byn,
            region_filter=dto.region_filter,
            geo_label=dto.geo_label,
            title_only=dto.title_only,
            is_active=dto.is_active,
            last_parsed_at=dto.last_parsed_at,
            created_at=dto.created_at,
        )


@final
@dataclass(frozen=True, slots=True)
class TierMapper(DtoTierMapperProtocol):
    def to_dto(self, entity: TierEntity) -> TierDTO:
        return TierDTO(
            name=entity.name,
            query_limit=entity.query_limit,
            parse_interval_seconds=entity.parse_interval_seconds,
            price_byn=entity.price_byn,
            sort_order=entity.sort_order,
        )

    def to_entity(self, dto: TierDTO) -> TierEntity:
        return TierEntity(
            name=dto.name,
            query_limit=dto.query_limit,
            parse_interval_seconds=dto.parse_interval_seconds,
            price_byn=dto.price_byn,
            sort_order=dto.sort_order,
        )


@final
@dataclass(frozen=True, slots=True)
class KufarItemMapper(DtoKufarItemMapperProtocol):
    def to_dto(self, entity: KufarItemEntity) -> KufarItemDTO:
        return KufarItemDTO(
            ad_id=entity.ad_id,
            subject=entity.subject,
            link=entity.link,
            price_byn=entity.price_byn,
            list_time=entity.list_time,
            image_urls=entity.image_urls,
            description=entity.description,
            negotiable=entity.negotiable,
            exchange_possible=entity.exchange_possible,
            location=entity.location,
            phone_hidden=entity.phone_hidden,
        )
