#!/usr/bin/env python3
"""Локальная проверка API и сохранение выданного SVG."""
import argparse
import json
import urllib.request
import uuid
from pathlib import Path

root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument("--plan",type=Path,default=root/"sample_plan.json")
parser.add_argument("--search",action="store_true",help="Искать маршрут без заданных poses")
parser.add_argument("--output",type=Path,default=Path("route.svg"))
args=parser.parse_args()
env=dict(line.split("=",1) for line in (root/".env").read_text(encoding="utf-8").splitlines() if "=" in line and not line.startswith("#"))
data=json.loads(args.plan.read_text(encoding="utf-8"))
if args.search:
    data.pop("poses",None)
request=urllib.request.Request("http://127.0.0.1:18080/check",
    data=json.dumps({"request_id":uuid.uuid4().hex,"plan":data}).encode(),
    headers={"Content-Type":"application/json","Authorization":"Bearer "+env["ROUTE_API_TOKEN"]})
with urllib.request.urlopen(request,timeout=40) as response:
    result=json.load(response)
args.output.write_text(result.pop("svg"),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
