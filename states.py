from aiogram.fsm.state import State, StatesGroup


class AddFlow(StatesGroup):
    choosing_kind = State()
    entering_amount = State()
    choosing_category = State()


class CheapFlow(StatesGroup):
    entering_name = State()
    entering_price = State()
    entering_store = State()
    confirming_replace = State()


class LimitFlow(StatesGroup):
    choosing_category = State()
    entering_limit = State()
