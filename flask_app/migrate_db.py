from sqlalchemy import inspect, text

from app import app
from models import db


def migrate_user_columns():
    with app.app_context():
        db.create_all()
        inspector = inspect(db.engine)
        existing_columns = {
            column["name"] for column in inspector.get_columns("users")
        }

        new_columns = {
            "role": "VARCHAR(20) NOT NULL DEFAULT 'viewer'",
            "display_name": "VARCHAR(100)",
            "image_filename": "VARCHAR(255)",
        }
        with db.engine.begin() as connection:
            for column, definition in new_columns.items():
                if column not in existing_columns:
                    connection.execute(
                        text(f"ALTER TABLE users ADD COLUMN {column} {definition}")
                    )


if __name__ == "__main__":
    migrate_user_columns()
    print("Database schema is ready.")
