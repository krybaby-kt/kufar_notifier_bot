from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.infrastructures.db.models.query import QueryModel


@final
@dataclass(frozen=True, slots=True)
class QueryDBMapper:
    """Mapper between ``QueryEntity`` (domain) and ``QueryModel`` (persistence)."""

    def to_entity(self, model: QueryModel) -> QueryEntity:
        return QueryEntity(
            id=model.id,
            user_id=model.user_id,
            query=model.query,
            category_id=model.category_id,
            category_label=model.category_label,
            price_min_byn=model.price_min_byn,
            price_max_byn=model.price_max_byn,
            region_filter=model.region_filter,
            geo_label=model.geo_label,
            title_only=model.title_only,
            is_active=model.is_active,
            last_parsed_at=model.last_parsed_at,
            created_at=model.created_at,
        )

    def to_model(self, entity: QueryEntity) -> QueryModel:
        return QueryModel(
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

    def update_model_from_entity(
        self,
        model: QueryModel,
        entity: QueryEntity,
    ) -> None:
        model.query = entity.query
        model.category_id = entity.category_id
        model.category_label = entity.category_label
        model.price_min_byn = entity.price_min_byn
        model.price_max_byn = entity.price_max_byn
        model.region_filter = entity.region_filter
        model.geo_label = entity.geo_label
        model.title_only = entity.title_only
        model.is_active = entity.is_active
