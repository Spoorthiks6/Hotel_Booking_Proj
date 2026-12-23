from datetime import datetime, timezone
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from pymongo import MongoClient

from app.config import settings
from app.database.mongo import create_indexes
from app.utils.auth import hash_password


def main() -> None:
    if not settings.mongodb_uri or not settings.mongodb_database:
        raise RuntimeError("MONGODB_URI and MONGODB_DATABASE must be configured")

    client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
        database = client[settings.mongodb_database]
        create_indexes(database)
        if database.users.count_documents(
            {"role": "head_admin", "isActive": {"$ne": False}}
        ):
            raise SystemExit("An active head admin already exists; refusing to create another.")

        name = input("Head admin name: ").strip()
        email_input = input("Head admin email: ").strip()
        password = getpass("Password (at least 6 characters): ")
        if not name or not email_input or len(password) < 6:
            raise SystemExit("Name, email, and a password of at least 6 characters are required.")
        if len(password.encode("utf-8")) > 72:
            raise SystemExit("Password must be at most 72 UTF-8 bytes.")
        try:
            email = str(TypeAdapter(EmailStr).validate_python(email_input)).lower()
        except ValidationError as exc:
            raise SystemExit("Enter a valid email address.") from exc
        if database.users.find_one({"email": email}, {"_id": 1}) is not None:
            raise SystemExit("That email address is already registered.")
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        result = database.users.insert_one(
            {
                "name": name,
                "email": email,
                "passwordHash": hash_password(password),
                "role": "head_admin",
                "hotel": None,
                "allHotelsAccess": False,
                "isActive": True,
                "createdAt": now,
                "updatedAt": now,
            }
        )
        database["access_audit"].insert_one(
            {
                "actorUserId": None,
                "subjectUserId": result.inserted_id,
                "action": "head_admin_bootstrapped",
                "changes": {"role": "head_admin", "isActive": True},
                "createdAt": now,
            }
        )
        print(f"Created initial head admin: {email}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
