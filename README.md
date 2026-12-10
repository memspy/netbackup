# netbackup

Connects to network devices over SSH, collects the running configuration, stores it in a local
git repository and sends a diff to Telegram admins when a configuration has changed.

## Platforms

cisco_iosxe, cisco_nxos, cisco_iosxr, arista_eos, juniper_junos. The command per platform can be
overridden per device with `command`.

## Usage

    pip install -e ".[dev]"
    cp config.example.yaml config.yaml
    netbackup check --config config.yaml
    netbackup once --config config.yaml
    netbackup run --config config.yaml

Bot commands (admins only): `/status`, `/backup [device ...]`, `/help`.

## Local start
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    export PYTHONPATH=src
    cp config.example.yaml config.yaml
    cp .env.example .env   # fill in the values, then: set -a; source .env; set +a
    python -m netbackup check --config config.yaml
    python -m netbackup once --config config.yaml
    python -m netbackup run --config config.yaml



## Repository layout

One file per device: `configs/<device>.cfg`. Every change is one commit, so `git log -p` and
`git diff` work on the backup repository directly.

## Notes

Running configurations contain secrets (type 7 passwords, SNMP communities, keys). Keep the
backup repository private and restrict access to the `data` directory.
