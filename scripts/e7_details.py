import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.analysis import analyze
from app.scenario import parse_scenario

data = json.load(open("results/E7/E7_zone_change.json", encoding="utf-8"))
result = analyze(parse_scenario(data), with_insights=False)
after = dict(data)
after["trust"] = {"untrusted": data["whatif"]["untrusted"]}
after.pop("whatif", None)
after_result = analyze(parse_scenario(after), with_insights=False)
for method in result["selected"]:
    metrics = result["methods"][method]["metrics"]
    am = after_result["methods"][method]["metrics"]
    print(method, result["methods"][method]["stab_changed"], metrics["hops"]["mean"], am["hops"]["mean"], metrics["reach"]["mean"], am["reach"]["mean"], am["UTN"]["mean"])
