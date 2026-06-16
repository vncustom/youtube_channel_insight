from db import init_db
from config import SQLITE_DB_FILE

if __name__ == "__main__":
    init_db()
    print(f"Da tao database: {SQLITE_DB_FILE}")
