# backup_manager.py
import os
import sys
import shutil
from datetime import datetime, timedelta


def get_data_dir():
    if sys.platform == 'win32':
        base = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
    else:
        base = os.path.expanduser('~')
    return os.path.join(base, 'DrinksDepot')


def get_backup_dir():
    """Default backup location: Documents/DrinksDepot_Backups/"""
    docs = os.path.join(os.path.expanduser('~'), 'Documents')
    backup_dir = os.path.join(docs, 'DrinksDepot_Backups')
    os.makedirs(backup_dir, exist_ok=True)
    return backup_dir


def create_backup(custom_path=None):
    """Create a timestamped backup of the database"""
    db_path = os.path.join(get_data_dir(), 'depot.db')
    if not os.path.exists(db_path):
        return None, "No database found to backup."

    backup_dir = custom_path or get_backup_dir()
    os.makedirs(backup_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    backup_file = os.path.join(backup_dir, f'depot_backup_{timestamp}.db')

    try:
        shutil.copy2(db_path, backup_file)
        return backup_file, None
    except Exception as e:
        return None, str(e)


def auto_backup_if_needed():
    """Create a backup once per day automatically"""
    backup_dir = get_backup_dir()
    today = datetime.now().strftime('%Y-%m-%d')

    # Check if today's backup exists
    for file in os.listdir(backup_dir):
        if file.startswith(f'depot_backup_{today}'):
            return None  # Already backed up today

    return create_backup()


def list_backups(custom_path=None):
    """List all backup files, most recent first"""
    backup_dir = custom_path or get_backup_dir()
    if not os.path.exists(backup_dir):
        return []

    backups = []
    for file in sorted(os.listdir(backup_dir), reverse=True):
        if file.startswith('depot_backup_') and file.endswith('.db'):
            full_path = os.path.join(backup_dir, file)
            size_kb = os.path.getsize(full_path) / 1024
            mtime = datetime.fromtimestamp(os.path.getmtime(full_path))
            backups.append({
                'filename': file,
                'path': full_path,
                'size_kb': round(size_kb, 1),
                'date': mtime.strftime('%d %b %Y, %H:%M')
            })
    return backups


def restore_backup(backup_filename):
    """Restore a backup file over the current database"""
    backup_dir = get_backup_dir()
    backup_path = os.path.join(backup_dir, backup_filename)
    db_path = os.path.join(get_data_dir(), 'depot.db')

    if not os.path.exists(backup_path):
        return False, "Backup file not found."

    try:
        # Save a safety copy of current DB first
        if os.path.exists(db_path):
            safety = db_path + '.before_restore'
            shutil.copy2(db_path, safety)

        shutil.copy2(backup_path, db_path)
        return True, "Backup restored successfully. Please restart the app."
    except Exception as e:
        return False, str(e)


def cleanup_old_backups(keep_days=30):
    """Delete backups older than X days"""
    backup_dir = get_backup_dir()
    if not os.path.exists(backup_dir):
        return 0

    cutoff = datetime.now() - timedelta(days=keep_days)
    deleted = 0

    for file in os.listdir(backup_dir):
        if file.startswith('depot_backup_') and file.endswith('.db'):
            full_path = os.path.join(backup_dir, file)
            mtime = datetime.fromtimestamp(os.path.getmtime(full_path))
            if mtime < cutoff:
                try:
                    os.remove(full_path)
                    deleted += 1
                except:
                    pass
    return deleted