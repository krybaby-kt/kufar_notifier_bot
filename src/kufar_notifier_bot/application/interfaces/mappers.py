from abc import abstractmethod
from typing import Protocol

from kufar_notifier_bot.application.dtos.kufar_item import KufarItemDTO
from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.dtos.tier import TierDTO
from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity
from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.domain.entities.tier import TierEntity
from kufar_notifier_bot.domain.entities.user import UserEntity


class DtoUserMapperProtocol(Protocol):
    """Domain UserEntity <-> Application UserDTO mapper."""

    @abstractmethod
    def to_dto(self, entity: UserEntity) -> UserDTO: ...

    @abstractmethod
    def to_entity(self, dto: UserDTO) -> UserEntity: ...


class DtoQueryMapperProtocol(Protocol):
    """Domain QueryEntity <-> Application QueryDTO mapper."""

    @abstractmethod
    def to_dto(self, entity: QueryEntity) -> QueryDTO: ...

    @abstractmethod
    def to_entity(self, dto: QueryDTO) -> QueryEntity: ...


class DtoKufarItemMapperProtocol(Protocol):
    """Domain KufarItemEntity -> Application KufarItemDTO mapper."""

    @abstractmethod
    def to_dto(self, entity: KufarItemEntity) -> KufarItemDTO: ...


class DtoTierMapperProtocol(Protocol):
    """Domain TierEntity <-> Application TierDTO mapper."""

    @abstractmethod
    def to_dto(self, entity: TierEntity) -> TierDTO: ...

    @abstractmethod
    def to_entity(self, dto: TierDTO) -> TierEntity: ...
