# onionserve

Shares a directory on demand as a Tor site for download, optionally protected by
a password. The web server opens no TCP port, only a Unix socket.

## Installation (Linux, Python 3.10 or newer)

    sudo apt install tor
    ./setup.sh install

If your shell cannot find `onionserve`, log in again (this adds `~/.local/bin`
to the PATH).

## Uninstall

    ./setup.sh uninstall

Stops a running share and removes the program and `~/.local/state/onionserve`.
`tor`, your files and this folder are kept.

## Usage

    onionserve start ~/share --password    start sharing, prints the address
    onionserve status                      show directory and address
    onionserve stop                        stop sharing

Without `--password`, anyone who has the address can download everything.
Your friends open the address in Tor Browser; the user name does not matter.
Right after the start it can take one or two minutes until the site is
reachable.

- Every start creates a new address.
- Only one share runs at a time.
- Rebooting the computer ends the share.

## What is shared

- All files and subdirectories.
- Not shared: hidden entries (leading dot) and symlinks that point outside the
  directory.
- Directories that contain `~/.local/state/onionserve` (for example your home
  directory) are rejected.

## Data

In `~/.local/state/onionserve/`:

- `share/`: onion key and password hash, deleted on stop.
- `tor-data/`: Tor cache. It is kept so that Tor starts faster and keeps its
  entry guards.
- `onionserve.log`: log of the last share.

## Limitations

- Interrupted downloads cannot be resumed.
- Wrong passwords are throttled (one attempt per second).

## Tests

    python3 -m unittest discover -s tests
