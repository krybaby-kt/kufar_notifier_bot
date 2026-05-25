from aiogram.fsm.state import State, StatesGroup


class CreateQueryStates(StatesGroup):
    waiting_for_query = State()
    waiting_for_category = State()
    waiting_for_price = State()
    waiting_for_geo = State()
    waiting_for_title_only = State()


class EditQueryStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_category = State()
    waiting_for_price = State()
    waiting_for_geo = State()
    waiting_for_title_only = State()


class GrantSubscriptionStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_tier = State()
    waiting_for_duration = State()


class RevokeSubscriptionStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_confirm = State()


class EditTierStates(StatesGroup):
    waiting_for_field = State()
    waiting_for_value = State()
