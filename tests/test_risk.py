import pytest
from src.risk import idr_to_account_currency,size_from_symbol_info

def test_currency_conversion():
    assert idr_to_account_currency(1_000_000,16_000,"USD")==62.5
    assert idr_to_account_currency(1_000_000,16_000,"IDR")==1_000_000
    assert idr_to_account_currency(1_000_000,16_000,"USC")==6250

def test_minimum_lot_exceeds_budget_is_rejected():
    r=size_from_symbol_info(62.5,0.5,2300,2290,0.01,1.0,0.01,100,0.01)
    assert not r["ok"] and r["volume"]==0.0

def test_valid_size_rounds_down_to_step():
    r=size_from_symbol_info(1000,1,2300,2299,0.01,1.0,0.01,10,0.01)
    assert r["ok"]
    assert r["volume"]==0.1
    assert r["estimated_loss"]<=r["risk_budget"]

def test_invalid_broker_metadata_is_rejected():
    r=size_from_symbol_info(1000,1,2300,2299,0,1,0.01,10,0.01)
    assert not r["ok"]

def test_unsupported_currency_fails_closed():
    with pytest.raises(ValueError):
        idr_to_account_currency(1_000_000,16_000,"EUR")
