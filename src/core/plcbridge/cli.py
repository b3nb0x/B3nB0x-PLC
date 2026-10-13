"""CLI entry point: python -m plcbridge.cli --config <yaml>"""
import argparse


def main():
    ap = argparse.ArgumentParser(prog="plcbridge", description="PLC-Bridge daemon")
    ap.add_argument("--config", "-c", required=True, help="YAML config file")
    args = ap.parse_args()
    from .daemon import run
    run(args.config)


if __name__ == "__main__":
    main()
