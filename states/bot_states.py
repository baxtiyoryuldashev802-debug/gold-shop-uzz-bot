from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class BuyGoldState(StatesGroup):
    choosing_package = State()
    entering_custom_gold = State()
    entering_standoff_id = State()
    entering_promo = State()
    confirming_order = State()
    choosing_payment_method = State()
    uploading_receipt = State()
    uploading_skin_photo = State()


class ReviewState(StatesGroup):
    choosing_rating = State()
    entering_text = State()


class CalculatorState(StatesGroup):
    entering_gold = State()


class OwnerPackageState(StatesGroup):
    entering_gold = State()
    entering_price = State()
    entering_discount = State()
    editing_price = State()


class OwnerPaymentMethodState(StatesGroup):
    entering_name = State()
    entering_requisites = State()
    entering_instructions = State()
    editing_requisites = State()


class OwnerPromoState(StatesGroup):
    entering_code = State()
    entering_discount = State()
    entering_max_uses = State()


class OwnerRejectPaymentState(StatesGroup):
    entering_reason = State()


class OwnerFulfillOrderState(StatesGroup):
    uploading_proof_photo = State()


class OwnerAdminManageState(StatesGroup):
    entering_telegram_id = State()


class OwnerSettingState(StatesGroup):
    entering_value = State()


class DevConfigState(StatesGroup):
    entering_setting_key = State()
    entering_setting_value = State()
