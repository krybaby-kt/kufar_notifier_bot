from collections.abc import AsyncIterator

from aiogram import Bot
from dishka import Provider, Scope, from_context, provide
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kufar_notifier_bot.application.interfaces.ad_details_cache import (
    AdDetailsCacheProtocol,
)
from kufar_notifier_bot.application.interfaces.kufar_api import (
    KufarApiClientProtocol,
    KufarCountApiClientProtocol,
    KufarGeoApiClientProtocol,
)
from kufar_notifier_bot.application.interfaces.mappers import (
    DtoKufarItemMapperProtocol,
    DtoQueryMapperProtocol,
    DtoTierMapperProtocol,
    DtoUserMapperProtocol,
)
from kufar_notifier_bot.application.interfaces.notifier import (
    ItemNotifierProtocol,
)
from kufar_notifier_bot.application.interfaces.repositories import (
    QueryCreationLogRepositoryProtocol,
    QueryRepositoryProtocol,
    SeenItemRepositoryProtocol,
    TierRepositoryProtocol,
    UserRepositoryProtocol,
)
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.application.mappers import (
    KufarItemMapper,
    QueryMapper,
    TierMapper,
    UserMapper,
)
from kufar_notifier_bot.application.use_cases.create_query import CreateQueryUseCase
from kufar_notifier_bot.application.use_cases.delete_query import DeleteQueryUseCase
from kufar_notifier_bot.application.use_cases.get_or_create_user import (
    GetOrCreateUserUseCase,
)
from kufar_notifier_bot.application.use_cases.get_user_query import GetUserQueryUseCase
from kufar_notifier_bot.application.use_cases.grant_subscription import (
    GrantSubscriptionUseCase,
)
from kufar_notifier_bot.application.use_cases.list_all_queries import (
    ListAllQueriesUseCase,
)
from kufar_notifier_bot.application.use_cases.list_categories_for_query import (
    ListCategoriesForQueryUseCase,
)
from kufar_notifier_bot.application.use_cases.list_geo_nodes import (
    ListGeoNodesUseCase,
)
from kufar_notifier_bot.application.use_cases.list_subscribers import (
    ListSubscribersUseCase,
)
from kufar_notifier_bot.application.use_cases.list_tiers import ListTiersUseCase
from kufar_notifier_bot.application.use_cases.list_user_queries import (
    ListUserQueriesUseCase,
)
from kufar_notifier_bot.application.use_cases.parse_query import ParseQueryUseCase
from kufar_notifier_bot.application.use_cases.revoke_subscription import (
    RevokeSubscriptionUseCase,
)
from kufar_notifier_bot.application.use_cases.run_user_parser_cycle import (
    RunUserParserCycleUseCase,
)
from kufar_notifier_bot.application.use_cases.update_query import (
    SetQueryActiveUseCase,
    SetQueryCategoryUseCase,
    SetQueryGeoUseCase,
    SetQueryPriceUseCase,
    SetQueryTitleOnlyUseCase,
    UpdateQueryTextUseCase,
)
from kufar_notifier_bot.application.use_cases.update_tier import UpdateTierUseCase
from kufar_notifier_bot.config.settings import Settings
from kufar_notifier_bot.infrastructures.cache.redis_ad_details_cache import (
    NullAdDetailsCache,
    RedisAdDetailsCache,
)
from kufar_notifier_bot.infrastructures.db.mappers.query_db_mapper import QueryDBMapper
from kufar_notifier_bot.infrastructures.db.mappers.tier_db_mapper import TierDBMapper
from kufar_notifier_bot.infrastructures.db.mappers.user_db_mapper import UserDBMapper
from kufar_notifier_bot.infrastructures.db.repositories.query import (
    QueryRepositorySQLAlchemy,
)
from kufar_notifier_bot.infrastructures.db.repositories.query_creation_log import (
    QueryCreationLogRepositorySQLAlchemy,
)
from kufar_notifier_bot.infrastructures.db.repositories.seen_item import (
    SeenItemRepositorySQLAlchemy,
)
from kufar_notifier_bot.infrastructures.db.repositories.tier import (
    TierRepositorySQLAlchemy,
)
from kufar_notifier_bot.infrastructures.db.repositories.user import (
    UserRepositorySQLAlchemy,
)
from kufar_notifier_bot.infrastructures.db.session import (
    create_engine,
    get_session_factory,
)
from kufar_notifier_bot.infrastructures.db.uow import UnitOfWorkSQLAlchemy
from kufar_notifier_bot.infrastructures.http.kufar_api_client import (
    KufarApiClient,
    KufarCountApiClient,
    KufarGeoApiClient,
)
from kufar_notifier_bot.presentation.bot.notifier import AiogramItemNotifier


class SettingsProvider(Provider):
    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        return Settings()


class BotProvider(Provider):
    """Exposes the aiogram Bot instance injected via container context."""

    bot = from_context(Bot, scope=Scope.APP)


class DatabaseProvider(Provider):
    @provide(scope=Scope.APP)
    async def get_session_factory(
        self,
        settings: Settings,
    ) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
        engine = create_engine(settings.database_url, is_echo=settings.debug)
        factory = get_session_factory(engine)
        try:
            yield factory
        finally:
            await engine.dispose()

    @provide(scope=Scope.REQUEST)
    async def get_session(
        self,
        factory: async_sessionmaker[AsyncSession],
    ) -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session


class MapperProvider(Provider):
    @provide(scope=Scope.APP)
    def get_user_mapper(self) -> DtoUserMapperProtocol:
        return UserMapper()

    @provide(scope=Scope.APP)
    def get_query_mapper(self) -> DtoQueryMapperProtocol:
        return QueryMapper()

    @provide(scope=Scope.APP)
    def get_kufar_item_mapper(self) -> DtoKufarItemMapperProtocol:
        return KufarItemMapper()

    @provide(scope=Scope.APP)
    def get_tier_mapper(self) -> DtoTierMapperProtocol:
        return TierMapper()

    @provide(scope=Scope.APP)
    def get_user_db_mapper(self) -> UserDBMapper:
        return UserDBMapper()

    @provide(scope=Scope.APP)
    def get_query_db_mapper(self) -> QueryDBMapper:
        return QueryDBMapper()

    @provide(scope=Scope.APP)
    def get_tier_db_mapper(self) -> TierDBMapper:
        return TierDBMapper()


class RepositoryProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_user_repository(
        self,
        session: AsyncSession,
        mapper: UserDBMapper,
    ) -> UserRepositoryProtocol:
        return UserRepositorySQLAlchemy(session=session, mapper=mapper)

    @provide(scope=Scope.REQUEST)
    def get_query_repository(
        self,
        session: AsyncSession,
        mapper: QueryDBMapper,
    ) -> QueryRepositoryProtocol:
        return QueryRepositorySQLAlchemy(session=session, mapper=mapper)

    @provide(scope=Scope.REQUEST)
    def get_seen_item_repository(
        self,
        session: AsyncSession,
    ) -> SeenItemRepositoryProtocol:
        return SeenItemRepositorySQLAlchemy(session=session)

    @provide(scope=Scope.REQUEST)
    def get_tier_repository(
        self,
        session: AsyncSession,
        mapper: TierDBMapper,
    ) -> TierRepositoryProtocol:
        return TierRepositorySQLAlchemy(session=session, mapper=mapper)

    @provide(scope=Scope.REQUEST)
    def get_creation_log_repository(
        self,
        session: AsyncSession,
    ) -> QueryCreationLogRepositoryProtocol:
        return QueryCreationLogRepositorySQLAlchemy(session=session)


class UnitOfWorkProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_uow(
        self,
        session: AsyncSession,
        users: UserRepositoryProtocol,
        queries: QueryRepositoryProtocol,
        seen_items: SeenItemRepositoryProtocol,
        tiers: TierRepositoryProtocol,
        creation_log: QueryCreationLogRepositoryProtocol,
    ) -> UnitOfWorkProtocol:
        return UnitOfWorkSQLAlchemy(
            session=session,
            users=users,
            queries=queries,
            seen_items=seen_items,
            tiers=tiers,
            creation_log=creation_log,
        )


class ExternalApiProvider(Provider):
    @provide(scope=Scope.APP)
    def get_kufar_api_client(
        self,
        ad_cache: AdDetailsCacheProtocol,
    ) -> KufarApiClientProtocol:
        return KufarApiClient(ad_cache=ad_cache)

    @provide(scope=Scope.APP)
    def get_kufar_count_client(self) -> KufarCountApiClientProtocol:
        return KufarCountApiClient()

    @provide(scope=Scope.APP)
    def get_kufar_geo_client(self) -> KufarGeoApiClientProtocol:
        return KufarGeoApiClient()


class CacheProvider(Provider):
    @provide(scope=Scope.APP)
    async def get_redis(self, settings: Settings) -> AsyncIterator[Redis | None]:
        """One Redis client for the entire app lifetime, or None when
        REDIS_URL is empty (local dev without docker-compose).
        """
        if not settings.redis.redis_url:
            yield None
            return
        client = Redis.from_url(settings.redis.redis_url, decode_responses=True)
        try:
            yield client
        finally:
            await client.aclose()

    @provide(scope=Scope.APP)
    def get_ad_details_cache(
        self,
        settings: Settings,
        redis: Redis | None,
    ) -> AdDetailsCacheProtocol:
        if redis is None:
            return NullAdDetailsCache()
        return RedisAdDetailsCache(
            redis=redis,
            ttl_seconds=settings.redis.ad_cache_ttl_seconds,
        )


class NotifierProvider(Provider):
    @provide(scope=Scope.APP)
    def get_notifier(self, bot: Bot) -> ItemNotifierProtocol:
        return AiogramItemNotifier(bot=bot)


class UseCaseProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_or_create_user(
        self,
        uow: UnitOfWorkProtocol,
        user_mapper: DtoUserMapperProtocol,
    ) -> GetOrCreateUserUseCase:
        return GetOrCreateUserUseCase(uow=uow, user_mapper=user_mapper)

    @provide(scope=Scope.REQUEST)
    def list_user_queries(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> ListUserQueriesUseCase:
        return ListUserQueriesUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def create_query(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> CreateQueryUseCase:
        return CreateQueryUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def list_tiers(
        self,
        uow: UnitOfWorkProtocol,
        tier_mapper: DtoTierMapperProtocol,
    ) -> ListTiersUseCase:
        return ListTiersUseCase(uow=uow, tier_mapper=tier_mapper)

    @provide(scope=Scope.REQUEST)
    def update_tier(
        self,
        uow: UnitOfWorkProtocol,
        tier_mapper: DtoTierMapperProtocol,
    ) -> UpdateTierUseCase:
        return UpdateTierUseCase(uow=uow, tier_mapper=tier_mapper)

    @provide(scope=Scope.REQUEST)
    def delete_query(self, uow: UnitOfWorkProtocol) -> DeleteQueryUseCase:
        return DeleteQueryUseCase(uow=uow)

    @provide(scope=Scope.REQUEST)
    def get_user_query(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> GetUserQueryUseCase:
        return GetUserQueryUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def update_query_text(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> UpdateQueryTextUseCase:
        return UpdateQueryTextUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def set_query_category(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> SetQueryCategoryUseCase:
        return SetQueryCategoryUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def set_query_price(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> SetQueryPriceUseCase:
        return SetQueryPriceUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def set_query_geo(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> SetQueryGeoUseCase:
        return SetQueryGeoUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def set_query_title_only(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> SetQueryTitleOnlyUseCase:
        return SetQueryTitleOnlyUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def set_query_active(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> SetQueryActiveUseCase:
        return SetQueryActiveUseCase(uow=uow, query_mapper=query_mapper)

    @provide(scope=Scope.REQUEST)
    def list_geo_nodes(
        self,
        geo_client: KufarGeoApiClientProtocol,
    ) -> ListGeoNodesUseCase:
        return ListGeoNodesUseCase(geo_client=geo_client)

    @provide(scope=Scope.REQUEST)
    def grant_subscription(
        self,
        uow: UnitOfWorkProtocol,
        user_mapper: DtoUserMapperProtocol,
    ) -> GrantSubscriptionUseCase:
        return GrantSubscriptionUseCase(uow=uow, user_mapper=user_mapper)

    @provide(scope=Scope.REQUEST)
    def revoke_subscription(
        self,
        uow: UnitOfWorkProtocol,
        user_mapper: DtoUserMapperProtocol,
    ) -> RevokeSubscriptionUseCase:
        return RevokeSubscriptionUseCase(uow=uow, user_mapper=user_mapper)

    @provide(scope=Scope.REQUEST)
    def list_subscribers(
        self,
        uow: UnitOfWorkProtocol,
        user_mapper: DtoUserMapperProtocol,
    ) -> ListSubscribersUseCase:
        return ListSubscribersUseCase(uow=uow, user_mapper=user_mapper)

    @provide(scope=Scope.REQUEST)
    def list_all_queries(
        self,
        uow: UnitOfWorkProtocol,
        query_mapper: DtoQueryMapperProtocol,
        user_mapper: DtoUserMapperProtocol,
    ) -> ListAllQueriesUseCase:
        return ListAllQueriesUseCase(
            uow=uow,
            query_mapper=query_mapper,
            user_mapper=user_mapper,
        )

    @provide(scope=Scope.REQUEST)
    def list_categories(
        self,
        count_client: KufarCountApiClientProtocol,
    ) -> ListCategoriesForQueryUseCase:
        return ListCategoriesForQueryUseCase(count_client=count_client)

    @provide(scope=Scope.REQUEST)
    def parse_query(
        self,
        uow: UnitOfWorkProtocol,
        api_client: KufarApiClientProtocol,
        item_mapper: DtoKufarItemMapperProtocol,
    ) -> ParseQueryUseCase:
        return ParseQueryUseCase(
            uow=uow,
            api_client=api_client,
            item_mapper=item_mapper,
        )

    @provide(scope=Scope.REQUEST)
    def run_user_parser_cycle(
        self,
        uow: UnitOfWorkProtocol,
        parse: ParseQueryUseCase,
        notifier: ItemNotifierProtocol,
        query_mapper: DtoQueryMapperProtocol,
    ) -> RunUserParserCycleUseCase:
        return RunUserParserCycleUseCase(
            uow=uow,
            parse_query=parse,
            notifier=notifier,
            query_mapper=query_mapper,
        )
