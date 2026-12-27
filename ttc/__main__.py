"""python -m ttc update            download, clean, learn, check and load into PostgreSQL
python -m ttc export FOLDER     save every answer of the API as a file, for a static site
"""

import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ttc", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("update")
    commands.add_parser("export").add_argument("folder", type=Path)
    args = parser.parse_args()

    if args.command == "update":
        from .pipeline import update

        update()
    else:
        from .api import export

        export(args.folder)


if __name__ == "__main__":
    main()
