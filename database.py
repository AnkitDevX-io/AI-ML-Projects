import sqlite3
import config
import os

# Ensure database file exists in correct path
DB_PATH = config.DB_PATH if hasattr(config, 'DB_PATH') else "database.db"

def get_connection():
    """Create and return a database connection."""
    # If DB_PATH has subdirectories, ensure they exist
    if '/' in DB_PATH:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def migrate_existing_database():
    """
    Auto-migrate existing database to add new Cloudinary columns.
    Called automatically by create_table() if table exists but columns are missing.
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Check if events table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='events'")
        if not cursor.fetchone():
            conn.close()
            return False  # Table doesn't exist, will be created
        
        # Get existing columns
        cursor.execute("PRAGMA table_info(events)")
        columns = [col[1] for col in cursor.fetchall()]
        
        migrations_done = []
        
        # Add cloud_url column if missing
        if 'cloud_url' not in columns:
            cursor.execute("ALTER TABLE events ADD COLUMN cloud_url TEXT")
            migrations_done.append('cloud_url')
        
        # Add camera_id column if missing
        if 'camera_id' not in columns:
            cursor.execute("ALTER TABLE events ADD COLUMN camera_id TEXT")
            migrations_done.append('camera_id')
        
        # Add upload_status column if missing
        if 'upload_status' not in columns:
            cursor.execute("ALTER TABLE events ADD COLUMN upload_status TEXT DEFAULT 'pending'")
            migrations_done.append('upload_status')
            
            # Set default status for existing records
            cursor.execute("UPDATE events SET upload_status = 'local_only' WHERE upload_status IS NULL")
        
        conn.commit()
        conn.close()
        
        if migrations_done:
            print(f"🔄 Database migrated! Added columns: {', '.join(migrations_done)}")
        
        return True
        
    except Exception as e:
        print(f"⚠️ Migration warning: {e}")
        return False

def create_table():
    """Create events table with cloud storage support."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='events'")
        table_exists = cursor.fetchone() is not None
        
        if table_exists:
            conn.close()
            # Table exists - try to migrate it
            migrate_existing_database()
        else:
            # Create new table with all columns
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    cloud_url TEXT,
                    camera_id TEXT,
                    upload_status TEXT DEFAULT 'pending'
                )
            ''')
            conn.commit()
            conn.close()
            print("✅ Database initialized successfully.")
    except Exception as e:
        print(f"❌ Error creating table: {e}")

def insert_event(timestamp, event_type, file_path, cloud_url=None, camera_id=None, upload_status='pending'):
    """Insert a new event record with cloud storage info."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO events (timestamp, event_type, file_path, cloud_url, camera_id, upload_status)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (timestamp, event_type, file_path, cloud_url, camera_id, upload_status))
        event_id = cursor.lastrowid
        conn.commit()
        conn.close()
        print(f"🧾 DB Logged → {event_type} | Camera: {camera_id} | Status: {upload_status}")
        return event_id
    except Exception as e:
        print(f"❌ Error inserting event: {e}")
        return None

def update_cloud_url(event_id, cloud_url, upload_status='uploaded'):
    """Update event record with Cloudinary URL after successful upload."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE events 
            SET cloud_url = ?, upload_status = ?
            WHERE id = ?
        ''', (cloud_url, upload_status, event_id))
        conn.commit()
        conn.close()
        print(f"☁️ DB Updated → Event ID {event_id} with cloud URL")
        return True
    except Exception as e:
        print(f"❌ Error updating cloud URL: {e}")
        return False

def fetch_all_events():
    """Fetch all stored events in descending order (latest first)."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events ORDER BY id DESC")
        rows = cursor.fetchall()
        conn.close()
        return rows
    except Exception as e:
        print(f"❌ Error fetching events: {e}")
        return []

def fetch_events_by_camera(camera_id):
    """Fetch events for a specific camera."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE camera_id = ? ORDER BY id DESC", (camera_id,))
        rows = cursor.fetchall()
        conn.close()
        return rows
    except Exception as e:
        print(f"❌ Error fetching events for camera {camera_id}: {e}")
        return []

def delete_event(event_id: int):
    """Delete an event record from the database by ID."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM events WHERE id = ?", (event_id,))
        conn.commit()
        conn.close()
        print(f"🗑 DB Deleted event ID: {event_id}")
        return True
    except Exception as e:
        print(f"❌ Error deleting event: {e}")
        return False

def get_pending_uploads():
    """Get all events that haven't been uploaded to cloud yet."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE upload_status = 'pending'")
        rows = cursor.fetchall()
        conn.close()
        return rows
    except Exception as e:
        print(f"❌ Error fetching pending uploads: {e}")
        return []

def get_database_stats():
    """Get database statistics for monitoring."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Total events
        cursor.execute("SELECT COUNT(*) FROM events")
        total = cursor.fetchone()[0]
        
        # Uploaded events
        cursor.execute("SELECT COUNT(*) FROM events WHERE upload_status = 'uploaded'")
        uploaded = cursor.fetchone()[0]
        
        # Pending events
        cursor.execute("SELECT COUNT(*) FROM events WHERE upload_status = 'pending'")
        pending = cursor.fetchone()[0]
        
        # Failed events
        cursor.execute("SELECT COUNT(*) FROM events WHERE upload_status = 'failed'")
        failed = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            'total': total,
            'uploaded': uploaded,
            'pending': pending,
            'failed': failed
        }
    except Exception as e:
        print(f"❌ Error fetching stats: {e}")
        return None