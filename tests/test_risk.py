from src.risk import idr_to_account_currency,size_from_symbol_info

def test_currency_conversion():
    assert idr_to_account_currency(1_000_000,16_000,"USD")==62.5
    assert idr_to_account_currency(1_000_000,16_000,"IDR")==1_000_000

def test_minimum_lot_exceeds_budget_is_rejected():
    r=size_from_symbol_info(62.5,0.5,2300,2290,0.01,1.0,0.01,100,0.01)
    assert not r["ok"] and r["volume"]==0.0
