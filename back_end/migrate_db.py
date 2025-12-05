"""
Database migration script to update the reviews table schema.
Run this once to fix the database schema.
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "db.sqlite"

def migrate_database():
    """Migrate the database from old schema to new schema."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    try:
        # Check if old schema exists (has 'text' column)
        cur.execute("PRAGMA table_info(reviews)")
        columns = [row[1] for row in cur.fetchall()]
        
        needs_migration = False
        
        # Check if we need to migrate
        if 'text' in columns and 'review_text' not in columns:
            print("Migrating database: renaming 'text' to 'review_text'...")
            needs_migration = True
            
            # Clean up any leftover tables from previous failed migrations
            cur.execute("DROP TABLE IF EXISTS reviews_new")
            
            # SQLite doesn't support ALTER TABLE RENAME COLUMN in older versions
            # So we'll create a new table and copy data
            cur.execute("""
                CREATE TABLE reviews_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    movie_id TEXT NOT NULL,
                    review_text TEXT,
                    sentiment REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Copy data from old table
            cur.execute("""
                INSERT INTO reviews_new (id, movie_id, review_text, sentiment, created_at)
                SELECT id, CAST(movie_id AS TEXT), text, sentiment, created_at
                FROM reviews
            """)
            
            # Drop old table
            cur.execute("DROP TABLE reviews")
            
            # Rename new table
            cur.execute("ALTER TABLE reviews_new RENAME TO reviews")
            
            print("[OK] Migration complete: 'text' renamed to 'review_text'")
        
        # Check if movie_id needs to be converted from INTEGER to TEXT
        cur.execute("PRAGMA table_info(reviews)")
        columns = cur.fetchall()
        movie_id_col = next((col for col in columns if col[1] == 'movie_id'), None)
        
        if movie_id_col and movie_id_col[2] == 'INTEGER':
            print("Migrating database: converting movie_id from INTEGER to TEXT...")
            # Clean up any leftover tables
            cur.execute("DROP TABLE IF EXISTS reviews_new")
            
            # Create new table with TEXT movie_id
            cur.execute("""
                CREATE TABLE reviews_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    movie_id TEXT NOT NULL,
                    review_text TEXT,
                    sentiment REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Copy data, converting movie_id to TEXT
            cur.execute("""
                INSERT INTO reviews_new (id, movie_id, review_text, sentiment, created_at)
                SELECT id, CAST(movie_id AS TEXT), review_text, sentiment, created_at
                FROM reviews
            """)
            
            # Drop old table
            cur.execute("DROP TABLE reviews")
            
            # Rename new table
            cur.execute("ALTER TABLE reviews_new RENAME TO reviews")
            
            print("[OK] Migration complete: movie_id converted to TEXT")
        
        if not needs_migration and movie_id_col and movie_id_col[2] == 'TEXT':
            print("Database schema is already up to date!")
        else:
            conn.commit()
            print("[OK] Database migration completed successfully!")
            
    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Migration failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("Starting database migration...")
    migrate_database()
    print("Done!")

