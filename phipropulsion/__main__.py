import argparse
import json


def main():
    parser = argparse.ArgumentParser(description="Local scalar membrane research")
    parser.add_argument("command", choices=["scope"])
    parser.parse_args()
    print(json.dumps({"schema":"phipropulsion.scope.v1","model":"linear_scalar_membrane",
                      "authority":"none","physical_thrust":False,"maxwell":"deferred"},sort_keys=True))


if __name__=="__main__":
    main()
