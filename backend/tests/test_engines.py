from app.engines.strategy import Candle, build_zone, direction_state, lower_wick
from app.engines.breadth import breadth_snapshot

def test_wick_thresholds_are_configurable():
    rows = [Candle('09:15',100,105,90,100), Candle('09:16',100,106,95,101)]
    assert lower_wick(rows[0]) == 10
    assert build_zone(rows, 15).formation_time == '09:16'
    assert build_zone(rows, 91.6).formed is False

def test_zone_uses_completing_candle_range():
    z = build_zone([Candle('09:15',100,104,90,100)], 10)
    assert (z.high,z.low,z.mid) == (104,90,97)

def test_three_closes_confirm_put_and_reclaim_resets():
    assert direction_state([99,98,97],100)['confirmed_put'] is True
    assert direction_state([99,101,99,98],100)['state'] == 'PUT_PENDING'

def test_breadth_excludes_unformed_and_missing_stock_candles():
    r = breadth_snapshot([{'zone_formed':True,'close':110,'zone_high':105,'zone_low':95},{'zone_formed':True,'close':95,'zone_high':105,'zone_low':95},{'zone_formed':False,'close':120,'zone_high':105,'zone_low':95},{'zone_formed':True,'close':None,'zone_high':105,'zone_low':95}])
    assert r['eligible'] == 2
    assert r['counts'] == {'ABOVE':1,'BELOW':0,'INSIDE':1}
