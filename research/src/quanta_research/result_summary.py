"""Bounded desktop projection of a verified experiment artifact."""

import json
from pathlib import Path
import sys

from quanta_research.backtest_worker import reopen_result


def summary(root,key):
    result=reopen_result(root/"experiments",key)
    return {"id":key,"benchmark":result.get("benchmark"),"config":result["config"],"metrics":result["metrics"],
            "decisions":len(result["decisions"]),"orders":len(result["orders"]),
            "fillCount":len(result["fills"]),"recentFills":result["fills"][-10:]}


if __name__ == "__main__":
    print(json.dumps(summary(Path(sys.argv[1]),sys.argv[2])))
