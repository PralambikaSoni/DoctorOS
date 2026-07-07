import sys
import os

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.modules.clinic.system_router import perform_db_backup

def main():
    print("Initializing manual SQLite Database Backup...")
    try:
        filename = perform_db_backup()
        print(f"Database backup completed successfully! Snapshot saved as: backups/{filename}")
    except Exception as e:
        print(f"ERROR: Database backup failed: {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
