import argparse
from getpass import getpass

from sqlalchemy.orm import Session

from server.auth.verify import find_client, hash_api_key
from server.db.engine import get_engine
from server.db.models import ApiClient


READ_TOOLS = (
    "machine_status",
    "inventory_check",
    "maintenance_schedule",
    "production_metrics",
    "predict_failure_risk",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Register a local MCP client")
    parser.add_argument("name")
    parser.add_argument("--role", choices=("reader", "operator"), default="reader")
    args = parser.parse_args()
    if not args.name.strip() or len(args.name) > 100:
        parser.error("name must be nonblank and at most 100 characters")

    key = getpass("Enter a randomly generated API key: ")
    if len(key) < 32 or not key.isascii() or not key.isalnum():
        parser.error(
            "use a randomly generated alphanumeric key of at least 32 characters"
        )
    if find_client(key) is not None:
        parser.error("this API key is already registered")

    allowed_tools = list(READ_TOOLS)
    if args.role == "operator":
        allowed_tools.append("log_maintenance_event")
    with Session(get_engine()) as session, session.begin():
        session.add(
            ApiClient(
                name=args.name.strip(),
                key_hash=hash_api_key(key),
                role=args.role,
                allowed_tools=allowed_tools,
            )
        )
    print("Client registered.")


if __name__ == "__main__":
    main()
