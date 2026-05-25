from dishka import Provider

from kufar_notifier_bot.config.ioc.providers import (
    BotProvider,
    CacheProvider,
    DatabaseProvider,
    ExternalApiProvider,
    MapperProvider,
    NotifierProvider,
    RepositoryProvider,
    SettingsProvider,
    UnitOfWorkProvider,
    UseCaseProvider,
)


def get_providers() -> list[Provider]:
    """Returns the list of Dishka providers for dependency injection."""
    return [
        SettingsProvider(),
        BotProvider(),
        DatabaseProvider(),
        MapperProvider(),
        RepositoryProvider(),
        UnitOfWorkProvider(),
        CacheProvider(),
        ExternalApiProvider(),
        NotifierProvider(),
        UseCaseProvider(),
    ]
