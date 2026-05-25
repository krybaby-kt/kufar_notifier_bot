from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.domain.entities.tier import TierEntity
from kufar_notifier_bot.infrastructures.db.models.tier import TierModel


@final
@dataclass(frozen=True, slots=True)
class TierDBMapper:
    def to_entity(self, model: TierModel) -> TierEntity:
        return TierEntity(
            name=model.name,
            query_limit=model.query_limit,
            parse_interval_seconds=model.parse_interval_seconds,
            price_byn=model.price_byn,
            sort_order=model.sort_order,
        )

    def update_model_from_entity(
        self,
        model: TierModel,
        entity: TierEntity,
    ) -> None:
        model.query_limit = entity.query_limit
        model.parse_interval_seconds = entity.parse_interval_seconds
        model.price_byn = entity.price_byn
        model.sort_order = entity.sort_order
