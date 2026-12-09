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

## Repository layout

One file per device: `configs/<device>.cfg`. Every change is one commit, so `git log -p` and
`git diff` work on the backup repository directly.

## Notes

Running configurations contain secrets (type 7 passwords, SNMP communities, keys). Keep the
backup repository private and restrict access to the `data` directory.
