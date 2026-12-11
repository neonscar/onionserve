import argparse
import getpass
import sys
from pathlib import Path

from onionserve import auth, config, service


MIN_PASSWORD_LENGTH = 8


def ask_password() -> dict[str, str]:
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise config.ConfigError(
            f"Password needs at least {MIN_PASSWORD_LENGTH} characters"
        )
    if getpass.getpass("Repeat password: ") != password:
        raise config.ConfigError("Passwords do not match")
    return auth.hash_password(password)


def start(args:argparse.Namespace) -> int:
    directory = config.check_directory(Path(args.directory))
    password = ask_password() if args.password else None
    protection = "with password" if password else "WITHOUT password"
    print(f"Starting Tor, sharing {directory} ({protection}) ...", flush=True)
    print(service.start(config.Config(str(directory), password)))
    return 0


def stop(args:argparse.Namespace) -> int:
    print("Stopped" if service.stop() else "Nothing was running")
    return 0


def status(args:argparse.Namespace) -> int:
    current = service.status()
    if current is None:
        print("Not running")
        return 0
    settings, address = current
    print(f"Directory: {settings.directory}")
    print(f"Password:  {'yes' if settings.password else 'no'}")
    print(f"Address:   {address or 'not ready yet'}")
    return 0


def daemon(args:argparse.Namespace) -> int:
    return service.run_daemon()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="onionserve")
    commands = parser.add_subparsers(
        required=True, metavar="{start,stop,status}"
    )

    command = commands.add_parser("start", help="share a directory")
    command.add_argument("directory")
    command.add_argument("--password", action="store_true")
    command.set_defaults(action=start)

    command = commands.add_parser("stop", help="end the share")
    command.set_defaults(action=stop)

    command = commands.add_parser("status", help="show the current share")
    command.set_defaults(action=status)

    command = commands.add_parser("daemon")
    command.set_defaults(action=daemon)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.action(args)
    except (config.ConfigError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        return 130
