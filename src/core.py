import math
from statistics import NormalDist

MAX_PRICES = 100000
STRATEGIES = ('buyAndHold', 'smaCross', 'momentum')
EULER = 0.5772156649015329
_N = NormalDist()


def _int(data, key, default, lo, hi):
    v = data.get(key, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v != int(v):
        raise ValueError(f'"{key}" must be an integer')
    v = int(v)
    if v < lo or v > hi:
        raise ValueError(f'"{key}" must be between {lo} and {hi}')
    return v


def _parse_prices(raw):
    if isinstance(raw, str):
        tokens = raw.replace(',', ' ').replace(';', ' ').split()
        items = []
        for t in tokens:
            try:
                items.append(float(t))
            except ValueError:
                raise ValueError(f'"prices" contains a non-numeric value: {t[:20]}')
    elif isinstance(raw, (list, tuple)):
        items = list(raw)
    else:
        raise ValueError('"prices" must be an array of numbers or a string of numbers separated by commas')
    if len(items) < 3:
        raise ValueError('"prices" needs at least 3 values')
    if len(items) > MAX_PRICES:
        raise ValueError(f'"prices" has more than {MAX_PRICES} values')
    out = []
    for x in items:
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
            raise ValueError('every price must be a finite number greater than 0')
        out.append(float(x))
    return out


def _signals(p, strategy, fast, slow, lookback):
    n = len(p)
    if strategy == 'buyAndHold':
        return [1] * n
    sig = [0] * n
    if strategy == 'smaCross':
        pre = [0.0]
        for x in p:
            pre.append(pre[-1] + x)
        for t in range(slow - 1, n):
            f = (pre[t + 1] - pre[t + 1 - fast]) / fast
            s = (pre[t + 1] - pre[t + 1 - slow]) / slow
            sig[t] = 1 if f > s else 0
    else:
        for t in range(lookback, n):
            sig[t] = 1 if p[t] > p[t - lookback] else 0
    return sig


def _psr(sr, bench, T, skew, kurt):
    inner = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    if inner <= 0:
        return None
    z = (sr - bench) * math.sqrt(T - 1) / math.sqrt(inner)
    return _N.cdf(z)


def _r(x, nd=4):
    return None if x is None else round(x, nd)


def run(data: dict) -> list[dict]:
    if not isinstance(data, dict):
        raise ValueError('input must be an object')
    p = _parse_prices(data.get('prices'))
    strategy = data.get('strategy', 'smaCross')
    if strategy not in STRATEGIES:
        raise ValueError('"strategy" must be one of: ' + ', '.join(STRATEGIES))
    fast = _int(data, 'fastWindow', 10, 1, 5000)
    slow = _int(data, 'slowWindow', 30, 2, 5000)
    lookback = _int(data, 'lookback', 20, 1, 5000)
    if strategy == 'smaCross' and fast >= slow:
        raise ValueError('"fastWindow" must be smaller than "slowWindow"')
    fee_bps = data.get('feeBps', 10)
    if isinstance(fee_bps, bool) or not isinstance(fee_bps, (int, float)) or not math.isfinite(fee_bps) or fee_bps < 0 or fee_bps > 1000:
        raise ValueError('"feeBps" must be a number between 0 and 1000')
    fee = fee_bps / 10000.0
    ppy = _int(data, 'periodsPerYear', 365, 1, 100000)
    trials = _int(data, 'numTrials', 1, 1, 100000)
    tsv = data.get('trialSharpeVariance')
    if tsv is not None:
        if isinstance(tsv, bool) or not isinstance(tsv, (int, float)) or not math.isfinite(tsv) or tsv <= 0:
            raise ValueError('"trialSharpeVariance" must be a number greater than 0')

    n = len(p)
    sig = _signals(p, strategy, fast, slow, lookback)
    rets = []
    prev = 0
    entries = 0
    closed = []
    cur = None
    for i in range(1, n):
        r = p[i] / p[i - 1] - 1.0
        pos = sig[i - 1]
        cost = fee if pos != prev else 0.0
        s = pos * r - cost
        if pos == 1 and prev == 0:
            cur = 1.0
            entries += 1
        if cur is not None:
            cur *= 1.0 + s
        if pos == 0 and cur is not None:
            closed.append(cur - 1.0)
            cur = None
        prev = pos
        rets.append(s)
    if cur is not None:
        closed.append(cur - 1.0)

    T = len(rets)
    eq = 1.0
    peak = 1.0
    maxdd = 0.0
    for s in rets:
        eq *= 1.0 + s
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak
        if dd > maxdd:
            maxdd = dd
    total = eq - 1.0
    if eq > 0:
        ann_ret = (eq ** (ppy / T) - 1.0) * 100.0
    else:
        ann_ret = -100.0

    mean = sum(rets) / T
    var = sum((x - mean) ** 2 for x in rets) / (T - 1)
    sd = math.sqrt(var)
    notes = []
    sharpe = None
    ann_vol = None
    psr = None
    dsr = None
    if sd < 1e-12:
        notes.append('Strategy returns have zero variance, so Sharpe ratios are not defined.')
    else:
        sr = mean / sd
        sharpe = sr * math.sqrt(ppy)
        ann_vol = sd * math.sqrt(ppy) * 100.0
        if T < 5:
            notes.append('Fewer than 5 return periods: Probabilistic and Deflated Sharpe Ratio not computed.')
        else:
            sp = math.sqrt(sum((x - mean) ** 2 for x in rets) / T)
            skew = sum(((x - mean) / sp) ** 3 for x in rets) / T
            kurt = sum(((x - mean) / sp) ** 4 for x in rets) / T
            psr = _psr(sr, 0.0, T, skew, kurt)
            if trials > 1:
                v = tsv if tsv is not None else 1.0 / T
                sr0 = math.sqrt(v) * ((1.0 - EULER) * _N.inv_cdf(1.0 - 1.0 / trials) + EULER * _N.inv_cdf(1.0 - 1.0 / (trials * math.e)))
                dsr = _psr(sr, sr0, T, skew, kurt)
                if tsv is None:
                    notes.append('trialSharpeVariance not given: assumed 1/T.')
            else:
                dsr = psr
    if dsr is None:
        verdict = 'insufficient_data'
    elif dsr >= 0.95:
        verdict = 'significant'
    else:
        verdict = 'not_significant'
    if entries == 0:
        notes.append('The strategy never entered a position on this data.')
    win = None
    if closed:
        win = sum(1 for x in closed if x > 0) / len(closed) * 100.0
    return [{
        'status': 'no_trades' if entries == 0 else 'ok',
        'strategy': strategy,
        'periods': T,
        'totalReturnPct': _r(total * 100.0),
        'annualizedReturnPct': _r(ann_ret),
        'annualizedVolatilityPct': _r(ann_vol),
        'sharpeRatio': _r(sharpe),
        'maxDrawdownPct': _r(maxdd * 100.0),
        'trades': entries,
        'winRatePct': _r(win),
        'buyAndHoldReturnPct': _r((p[-1] / p[0] - 1.0) * 100.0),
        'probabilisticSharpeRatio': _r(psr),
        'deflatedSharpeRatio': _r(dsr),
        'numTrials': trials,
        'verdict': verdict,
        'note': ' '.join(notes),
    }]
