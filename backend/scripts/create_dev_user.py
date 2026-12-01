
from getpass import getpass

from pwdlib import PasswordHash

from app.database.postgres import SessionLocal
from app.models import User


password_hash = PasswordHash.recommended()


def create_user():
    name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass("Password: ")

    if not name or not email or not password:
        print("All fields are required.")
        return

    db = SessionLocal()

    try:
        existing_user = db.query(User).filter(
            User.email == email
        ).first()

        if existing_user:
            print("This user already exists.")
            return

        user = User(
            full_name=name,
            email=email,
            hashed_password=password_hash.hash(password)
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print(f"Development user created. ID: {user.id}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_user()
