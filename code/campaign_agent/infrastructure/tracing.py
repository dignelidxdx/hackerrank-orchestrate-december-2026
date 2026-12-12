import json

class JsonlTraceRepository:
    def __init__(self,path):self.path=path
    def write(self,traces):
        self.path.parent.mkdir(parents=True,exist_ok=True);temp=self.path.with_suffix(self.path.suffix+".tmp")
        with temp.open("w",encoding="utf-8",newline="\n") as f:
            for trace in traces:f.write(json.dumps(trace,ensure_ascii=False,separators=(",",":"))+"\n")
        temp.replace(self.path)
