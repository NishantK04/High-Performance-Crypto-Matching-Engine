"""
Unit tests for MatchingEngine.

How to run tests:

    pytest tests/test_matching.py

This test suite verifies the core functionality of the cryptocurrency matching engine,
including correct handling of different order types (Market, Limit, IOC, FOK),
order book snapshots, Best Bid and Offer (BBO) calculations, and rejection of unsupported symbols.

Test coverage includes:
1. Market Order matching and execution
2. Limit Order resting in the book
3. Immediate-Or-Cancel (IOC) orders and partial fills
4. Fill-Or-Kill (FOK) orders and rejection handling
5. Order book snapshot correctness
6. Best Bid and Offer (BBO) calculation
7. Invalid symbol handling
"""

import pytest
from decimal import Decimal
from engine.matching_engine import MatchingEngine
from engine.order import Order
from engine.order_types import OrderType, OrderSide


@pytest.mark.asyncio
async def test_market_order_matching():
    engine = MatchingEngine(persist=False)

    sell_order = Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.SELL,
        quantity=Decimal("1"),
        price=Decimal("100")
    )
    await engine.process_order(sell_order)

    buy_order = Order(
        symbol="BTC-USDT",
        order_type=OrderType.MARKET,
        side=OrderSide.BUY,
        quantity=Decimal("1")
    )
    trades, bbo = await engine.process_order(buy_order)

    assert len(trades) == 1
    assert trades[0].price == Decimal("100")
    assert trades[0].quantity == Decimal("1")
    assert bbo["best_bid"] is None
    assert bbo["best_ask"] is None


@pytest.mark.asyncio
async def test_limit_order_resting():
    engine = MatchingEngine(persist=False)

    order = Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.BUY,
        quantity=Decimal("2"),
        price=Decimal("90")
    )
    trades, bbo = await engine.process_order(order)

    assert len(trades) == 0
    assert bbo["best_bid"] == "90"


@pytest.mark.asyncio
async def test_ioc_partial_fill():
    engine = MatchingEngine(persist=False)

    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.SELL,
        quantity=Decimal("1"),
        price=Decimal("100")
    ))

    order = Order(
        symbol="BTC-USDT",
        order_type=OrderType.IOC,
        side=OrderSide.BUY,
        quantity=Decimal("2"),
        price=Decimal("101")
    )
    trades, bbo = await engine.process_order(order)

    assert len(trades) == 1
    assert trades[0].quantity == Decimal("1")
    assert trades[0].price == Decimal("100")


@pytest.mark.asyncio
async def test_fok_full_fill():
    engine = MatchingEngine(persist=False)

    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.SELL,
        quantity=Decimal("2"),
        price=Decimal("100")
    ))

    order = Order(
        symbol="BTC-USDT",
        order_type=OrderType.FOK,
        side=OrderSide.BUY,
        quantity=Decimal("2"),
        price=Decimal("101")
    )
    trades, bbo = await engine.process_order(order)

    assert len(trades) == 1
    assert trades[0].quantity == Decimal("2")


@pytest.mark.asyncio
async def test_fok_rejection():
    engine = MatchingEngine(persist=False)

    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.SELL,
        quantity=Decimal("1"),
        price=Decimal("100")
    ))

    order = Order(
        symbol="BTC-USDT",
        order_type=OrderType.FOK,
        side=OrderSide.BUY,
        quantity=Decimal("2"),
        price=Decimal("101")
    )
    trades, bbo = await engine.process_order(order)

    assert len(trades) == 0
    assert bbo is not None


@pytest.mark.asyncio
async def test_invalid_symbol():
    engine = MatchingEngine(persist=False)

    order = Order(
        symbol="INVALID-SYMBOL",
        order_type=OrderType.MARKET,
        side=OrderSide.BUY,
        quantity=Decimal("1")
    )
    trades, bbo = await engine.process_order(order)

    assert trades == []
    assert bbo is None


@pytest.mark.asyncio
async def test_order_book_snapshot():
    engine = MatchingEngine(persist=False)

    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.BUY,
        quantity=Decimal("1"),
        price=Decimal("90")
    ))
    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.SELL,
        quantity=Decimal("1"),
        price=Decimal("100")
    ))

    snapshot = engine.get_order_book_snapshot("BTC-USDT")
    assert snapshot["symbol"] == "BTC-USDT"
    assert snapshot["bids"][0][0] == "90"
    assert snapshot["asks"][0][0] == "100"


@pytest.mark.asyncio
async def test_bbo_calculation():
    engine = MatchingEngine(persist=False)

    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.SELL,
        quantity=Decimal("1"),
        price=Decimal("100")
    ))
    await engine.process_order(Order(
        symbol="BTC-USDT",
        order_type=OrderType.LIMIT,
        side=OrderSide.BUY,
        quantity=Decimal("1"),
        price=Decimal("90")
    ))

    bbo = engine.get_order_book_snapshot("BTC-USDT")["bbo"]
    assert bbo["best_bid"] == "90"
    assert bbo["best_ask"] == "100"
