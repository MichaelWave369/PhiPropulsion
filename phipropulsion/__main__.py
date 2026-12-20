import argparse
import json
from pathlib import Path


def read_queue(path):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result: raise ValueError("Duplicate manifest field")
            result[key]=value
        return result
    with Path(path).open("rb") as file:
        raw=file.read(8193)
    if len(raw)>8192: raise ValueError("Queue manifest exceeds input budget")
    value=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if (type(value) is not dict or set(value)!={"schema","jobs"}
            or value["schema"]!="phipropulsion.pilot-queue.v1"):
        raise ValueError("Expected scoped pilot queue v1")
    return value["jobs"]


def main():
    parser=argparse.ArgumentParser(description="Local scalar membrane research")
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("scope")
    bm=sub.add_parser("benchmark")
    bm.add_argument("--profile",choices=("smoke","fine"),default="smoke")
    camp=sub.add_parser("pilot")
    camp.add_argument("directory",type=Path)
    run=sub.add_parser("run")
    run.add_argument("--manifest",type=Path,required=True)
    run.add_argument("--directory",type=Path,required=True)
    args=parser.parse_args()
    if args.command=="scope":
        print(json.dumps({"schema":"phipropulsion.scope.v1","model":"linear_scalar_membrane",
                          "authority":"none","physical_thrust":False,"maxwell":"deferred"},sort_keys=True))
    elif args.command=="benchmark":
        from .refinement import sweep
        print(json.dumps(sweep((16,32,64) if args.profile=="smoke" else (64,128,256,512)),indent=2))
    elif args.command=="run":
        from .orchestrator import run_queue
        try: result=run_queue(args.directory,read_queue(args.manifest))
        except (ValueError,OSError,RecursionError) as err: parser.error(str(err))
        print(json.dumps(result,sort_keys=True))
    else:
        from .campaign import preview
        from .orchestrator import canonical
        envelope,report=preview(args.directory)
        for name,obj in (("preview.json",envelope),("pilot-report.json",report)):
            dest=args.directory/name
            raw=canonical(obj)
            if dest.is_symlink(): parser.error("Refusing symlink output")
            if dest.exists() and dest.read_bytes()!=raw: parser.error("No overwrite of prior report")
            if not dest.exists():
                with dest.open("xb") as fd: fd.write(raw)
        print(json.dumps({"status":"bounded_numerical_pilot","confirmed_geometry_comparisons":0,
                          "outputs":["preview.json","pilot-report.json"]}))


if __name__=="__main__": main()
