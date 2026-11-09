import os, shutil, sqlite3, datetime

DB_PATH = os.getenv("DEALHUNTER_DB_PATH", "data/deals.db")
BACKUP_DIR = os.getenv("DEALHUNTER_BACKUP_DIR", "backups")

def main():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(BACKUP_DIR, f"deals_{ts}.db")
    # safe copy using sqlite backup
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(dest)
    src.backup(dst)
    dst.close()
    src.close()
    print("backup", dest)
    # prune old backups (keep 14)
    files = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("deals_") and f.endswith(".db"))
    for f in files[:-14]:
        os.remove(os.path.join(BACKUP_DIR, f))

if __name__ == "__main__":
    main()
