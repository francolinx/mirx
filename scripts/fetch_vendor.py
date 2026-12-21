"""Clone the reference projects into vendor/ (git-ignored) for study.

    python scripts/fetch_vendor.py            # primary projects
    python scripts/fetch_vendor.py --all      # primary and secondary

Shallow clones only. Nothing is executed. A repository that fails to clone is reported and skipped.
Read each LICENSE before adapting any code, and record what you take in docs/THIRD_PARTY.md.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

PRIMARY = {
    "freefall": "https://github.com/walidboulanouar/freefall",
    "DeskDive": "https://github.com/lymvista/DeskDive",
    "opensky": "https://github.com/saadkamal/opensky",
    "localdive": "https://github.com/EschatiaLabs/localdive",
    "NanoSkydive": "https://github.com/TianyuCodings/NanoSkydive",
    "dota2bot-OpenHyperAI": "https://github.com/forest0xia/dota2bot-OpenHyperAI",
    "Dota-OpenHyperAI-Agent": "https://github.com/Maxxoto/Dota-OpenHyperAI-Agent",
}
SECONDARY = {
    "benson": "https://github.com/kenveroworks/benson",
    "opendive-sahil": "https://github.com/sahilmahendrakar/opendive",
    "icode-dive": "https://github.com/icodehq/icode-dive",
    "open-skydive-valen": "https://github.com/Valen-Team/open-skydive",
    "open-skydive-steelman": "https://github.com/Steelman-Labs/open-skydive",
    "open-skydive-anil": "https://github.com/Anil-matcha/open-skydive",
    "openskydive-wr-web": "https://github.com/wr-web/openskydive",
    "opendive-bot-hari": "https://github.com/BOT-HARI-01/opendive",
    "open-skydive-rikin": "https://github.com/Rikinshah787/open-skydive",
    "airglide": "https://github.com/castor639/airglide",
    "tiptour-macos": "https://github.com/milind-soni/tiptour-macos",
    "Skydive-Mobile": "https://github.com/kisara115522/Skydive-Mobile",
    "awesome-skydive-alternatives": "https://github.com/manuelpaulo/awesome-skydive-alternatives",
    "Awesome-SkyDive": "https://github.com/sleep2agi/Awesome-SkyDive",
    "paperclip": "https://github.com/paperclipai/paperclip",
    "d2ai": "https://github.com/2aius/d2ai",
    "dota2bot": "https://github.com/dragonghy/dota2bot",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="also clone the secondary projects")
    args = parser.parse_args()
    vendor = Path(__file__).resolve().parents[1] / "vendor"
    vendor.mkdir(exist_ok=True)
    repos = dict(PRIMARY, **(SECONDARY if args.all else {}))
    ok, failed = [], []
    for name, url in repos.items():
        dest = vendor / name
        if dest.exists():
            ok.append(name)
            continue
        try:
            proc = subprocess.run(
                ["git", "clone", "--depth", "1", "--no-tags", url, str(dest)],
                capture_output=True, text=True, timeout=600,
            )
        except subprocess.TimeoutExpired:
            failed.append(name)
            print(f"FAILED {name}: timed out after 600 s")
            continue
        (ok if proc.returncode == 0 else failed).append(name)
        if proc.returncode != 0:
            print(f"FAILED {name}: {proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else 'unknown error'}")
    print(f"cloned or present: {len(ok)}; failed: {len(failed)} {failed if failed else ''}")
    for name in ok:
        licences = [p.name for p in (vendor / name).glob("LICEN*")]
        print(f"  {name}: licence file {licences if licences else 'NOT FOUND - do not copy code'}")


if __name__ == "__main__":
    main()
