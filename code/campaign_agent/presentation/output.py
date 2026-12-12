from __future__ import annotations

import csv
import json
from decimal import Decimal
from typing import Any

OUTPUT_FIELDS=["case_id","allocations_json","unallocated_budget_usd","decision_metrics_json","creative_recommendations_json","comparisons_json","evidence_refs_json","rationale"]
JSON_FIELDS=set(OUTPUT_FIELDS)-{"case_id","unallocated_budget_usd","rationale"}

def _json(value:Any)->str:
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),sort_keys=True,default=lambda x:float(x) if isinstance(x,Decimal) else str(x))

class CsvOutputRepository:
    def __init__(self,path):self.path=path
    def write(self,plans):
        self.path.parent.mkdir(parents=True,exist_ok=True);temp=self.path.with_suffix(self.path.suffix+".tmp")
        with temp.open("w",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=OUTPUT_FIELDS,lineterminator="\n");writer.writeheader()
            for plan in plans:
                row={key:plan[key] for key in OUTPUT_FIELDS}
                for key in JSON_FIELDS:
                    if not isinstance(row[key],list) or any(not isinstance(x,dict) for x in row[key]):raise ValueError(f"{plan['case_id']} {key} must be array of objects")
                    row[key]=_json(row[key])
                row["unallocated_budget_usd"]=f"{Decimal(str(row['unallocated_budget_usd'])):.2f}";writer.writerow(row)
        temp.replace(self.path)

