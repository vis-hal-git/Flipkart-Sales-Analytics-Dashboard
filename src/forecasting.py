import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import SimpleExpSmoothing
from .analytics import periods


def forecast(d: pd.DataFrame, span=None) -> tuple[str, pd.DataFrame]:
    weeks = periods(d, "W-SUN", span).query("Full")
    if len(weeks) < 32 or weeks.Orders.min() < 1 or weeks.Orders.mean() < 5:
        return "Forecast withheld. Require 32 full consecutive weeks with orders and at least five orders per week on average.", pd.DataFrame()
    y = weeks.Revenue.to_numpy()
    n = int(.8 * len(y))
    train, test = y[:n], y[n:]
    # Scale to millions for stable optimization of squared errors.
    def fit(x: np.ndarray) -> float:
        model = SimpleExpSmoothing(x / 1e6, initialization_method="estimated")
        return float(model.fit().forecast(1)[0] * 1e6)

    result = pd.DataFrame({"Week": weeks.Period.iloc[n:], "Actual": test,
                           "Smoothing": fit(train), "Mean": train.mean()})
    lines = [f"{n} training weeks and {len(test)} later weeks held out at a fixed origin."]
    for name in ["Smoothing", "Mean"]:
        errors = result[name] - test
        lines.append(f"{name} MAE ₹{errors.abs().mean():,.2f}, RMSE ₹{np.sqrt((errors**2).mean()):,.2f}.")
    last = pd.Timestamp(weeks.Period.iloc[-1].split("/")[-1])
    end = span[1] if span else d["Order Date"].max()
    if end == last:
        lines.append(f"Smoothed baseline for week ending {(last + pd.Timedelta(days=7)):%d %b %Y} after refitting is ₹{fit(y):,.2f}.")
    lines.append("Use as a historical benchmark only. Annual seasonality cannot be validated.")
    return " ".join(lines), result
