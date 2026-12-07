"""Desktop-owned one-shot public download. Print only the committed dataset ID."""

from datetime import date, timedelta
from pathlib import Path
import sys

from quanta_research.binance_spot import BinanceSpotProvider
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_download import download_history, extend_history
from quanta_research.market_provider import HistoryRequest


def run(root, control, first, last, parent):
    epoch = date(1970, 1, 1)
    start = (date.fromisoformat(first) - epoch).days * 86400000
    end = (date.fromisoformat(last) + timedelta(days=1) - epoch).days * 86400000
    if not 0 <= start < end:
        raise ValueError("Invalid UTC date range.")
    def check():
        if (control / "cancel").exists():
            raise InterruptedError()
    store = DatasetCatalog(root)
    provider = BinanceSpotProvider()
    if parent:
        return extend_history(store, parent, provider, end, end, check_cancelled=check)
    return download_history(store, provider, HistoryRequest("binance", "BTCUSDT", 60000,
                            start, end, end), check_cancelled=check)


if __name__ == "__main__":
    try:
        print(run(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:]))
    except InterruptedError:
        sys.exit(2)
    except Exception:
        sys.exit(1)
