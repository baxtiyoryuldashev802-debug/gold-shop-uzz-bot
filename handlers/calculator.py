from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from keyboards.customer_kb import calculator_inline_kb
from middlewares.filters import MenuButtonFilter
from services.i18n import Translator
from services.pricing import calculate_marketplace_listing
from states.bot_states import CalculatorState
from utils.validators import parse_positive_int

router = Router(name="calculator")


@router.message(Command("calc"))
@router.message(MenuButtonFilter("menu_calculator"))
async def open_calculator(
    message: Message,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    await state.set_state(CalculatorState.entering_gold)
    await message.answer(
        translator.get(lang, "calc_prompt"),
        reply_markup=calculator_inline_kb(translator, lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "calc_close")
async def cb_calc_close(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    await state.clear()
    await callback.message.edit_text(translator.get(lang, "cancelled"))
    await callback.answer()


@router.callback_query(F.data.startswith("calc:"))
async def cb_calc_preset(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    amount = int(callback.data.split(":", 1)[1])
    res = calculate_marketplace_listing(amount)
    await state.set_state(CalculatorState.entering_gold)
    await callback.message.edit_text(
        translator.get(
            lang,
            "calc_result",
            desired_gold=res.desired_gold,
            listing_price=res.listing_price,
            commission=res.commission,
            net_received=res.net_received,
        ),
        reply_markup=calculator_inline_kb(translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(CalculatorState.entering_gold)
async def msg_calc_gold(
    message: Message,
    lang: str,
    translator: Translator,
) -> None:
    amount = parse_positive_int(message.text or "")
    if amount is None:
        await message.answer(translator.get(lang, "calc_invalid"), parse_mode="HTML")
        return

    res = calculate_marketplace_listing(amount)
    await message.answer(
        translator.get(
            lang,
            "calc_result",
            desired_gold=res.desired_gold,
            listing_price=res.listing_price,
            commission=res.commission,
            net_received=res.net_received,
        ),
        reply_markup=calculator_inline_kb(translator, lang),
        parse_mode="HTML",
    )
