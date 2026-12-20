# mirxdump (S-27)

Go dotabuff/manta program: parses a Dota 2 `.dem` replay and prints JSON lines (combat log, hero
and player-resource entities) for the laning study.

Setup (no sudo):
    curl -sL https://go.dev/dl/go1.27.5.linux-arm64.tar.gz -o runs/dota/tools/go.tar.gz
    mkdir -p ~/go-sdk && tar -xzf runs/dota/tools/go.tar.gz -C ~/go-sdk --strip-components=1
    git clone --depth 1 https://github.com/dotabuff/manta runs/dota/tools/manta
    cd scripts/linux/mirxdump && PATH="$HOME/go-sdk/bin:$PATH" GOFLAGS=-mod=mod go build -o ../../../runs/dota/tools/mirxdump_bin .

Run: runs/dota/tools/mirxdump_bin runs/dota/replays/<match>.dem > dump.jsonl
Proven on the public pro replay 9156164432 (138 MB .dem): parsed, 3 PlayerResource dumps.
