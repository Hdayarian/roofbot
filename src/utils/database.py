"""
Database utility for RoofBot.
Manages customers, intakes, photos, calls, and status tracking.
SQLite backend with backward compatibility for JSON files.
"""

import sqlite3
import os
from datetime import datetime
from src.utils.logging import get_logger

logger = get_logger(__name__)

DB_PATH = 'roofbot.db'


def init_database():
    """Initialize database with schema if it doesn't exist."""
    if os.path.exists(DB_PATH):
        logger.info("Database already exists")
        return
    
    logger.info("Creating new database...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Customers table
    cursor.execute('''
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT UNIQUE NOT NULL,
            name TEXT,
            address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Intakes table
    cursor.execute('''
        CREATE TABLE intakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            postal_code TEXT,
            unit_number TEXT,
            issue TEXT,
            urgency TEXT,
            visit_time TEXT,
            intake_type TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    ''')
    
    # Photos table
    cursor.execute('''
        CREATE TABLE photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            url TEXT,
            analysis TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    ''')
    
    # Calls table
    cursor.execute('''
        CREATE TABLE calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            recording_url TEXT,
            transcription TEXT,
            summary TEXT,
            language TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    ''')
    
    # Intake status table
    cursor.execute('''
        CREATE TABLE intake_status (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intake_id INTEGER NOT NULL,
            status TEXT DEFAULT 'new',
            notes TEXT,
            contacted_date TIMESTAMP,
            scheduled_date TIMESTAMP,
            completed_date TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(intake_id) REFERENCES intakes(id)
        )
    ''')
    
    conn.commit()
    conn.close()
    logger.info("Database created successfully")


def get_or_create_customer(phone: str, name: str = None) -> int:
    """
    Get or create a customer by phone number.
    Returns customer ID.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Check if customer exists
        cursor.execute('SELECT id FROM customers WHERE phone = ?', (phone,))
        result = cursor.fetchone()
        
        if result:
            logger.debug(f"Customer found: {phone}")
            return result[0]
        
        # Create new customer
        cursor.execute(
            'INSERT INTO customers (phone, name) VALUES (?, ?)',
            (phone, name)
        )
        conn.commit()
        customer_id = cursor.lastrowid
        logger.info(f"New customer created: {phone} (ID: {customer_id})")
        return customer_id
    
    finally:
        conn.close()


def get_customer_by_phone(phone: str) -> dict:
    """Get customer info by phone number."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT id, phone, name, address, created_at FROM customers WHERE phone = ?', (phone,))
        result = cursor.fetchone()
        
        if not result:
            return None
        
        return {
            'id': result[0],
            'phone': result[1],
            'name': result[2],
            'address': result[3],
            'created_at': result[4]
        }
    
    finally:
        conn.close()


def get_latest_intake(customer_id: int) -> dict:
    """Get the most recent intake for a customer."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            SELECT id, issue, urgency, visit_time, intake_type, created_at 
            FROM intakes 
            WHERE customer_id = ? 
            ORDER BY created_at DESC 
            LIMIT 1
        ''', (customer_id,))
        
        result = cursor.fetchone()
        
        if not result:
            return None
        
        return {
            'id': result[0],
            'issue': result[1],
            'urgency': result[2],
            'visit_time': result[3],
            'intake_type': result[4],
            'created_at': result[5]
        }
    
    finally:
        conn.close()


def save_intake(customer_id: int, issue: str, urgency: str, visit_time: str, postal_code: str = None, unit_number: str = None, intake_type: str = 'voice') -> int:
    """Save an intake and return intake ID."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO intakes (customer_id, postal_code, unit_number, issue, urgency, visit_time, intake_type)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (customer_id, postal_code, unit_number, issue, urgency, visit_time, intake_type))
        
        conn.commit()
        intake_id = cursor.lastrowid
        
        # Create status entry
        cursor.execute('''
            INSERT INTO intake_status (intake_id, status)
            VALUES (?, ?)
        ''', (intake_id, 'new'))
        
        conn.commit()
        logger.info(f"Intake saved: ID {intake_id} for customer {customer_id}")
        return intake_id
    
    finally:
        conn.close()


def update_customer_info(customer_id: int, name: str = None, address: str = None) -> bool:
    """Update customer information."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        if name:
            cursor.execute('UPDATE customers SET name = ? WHERE id = ?', (name, customer_id))
        if address:
            cursor.execute('UPDATE customers SET address = ? WHERE id = ?', (address, customer_id))
        
        cursor.execute('UPDATE customers SET updated_at = CURRENT_TIMESTAMP WHERE id = ?', (customer_id,))
        conn.commit()
        logger.info(f"Customer {customer_id} updated")
        return True
    
    except Exception as e:
        logger.error(f"Error updating customer: {e}")
        return False
    
    finally:
        conn.close()


def get_all_intakes(limit: int = 50) -> list:
    """Get all intakes with customer info, ordered by most recent."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            SELECT 
                i.id, 
                c.id as customer_id, 
                c.phone, 
                c.name, 
                c.address,
                i.issue, 
                i.urgency, 
                i.visit_time,
                i.intake_type,
                i.created_at,
                s.status
            FROM intakes i
            JOIN customers c ON i.customer_id = c.id
            LEFT JOIN intake_status s ON i.id = s.intake_id
            ORDER BY i.created_at DESC
            LIMIT ?
        ''', (limit,))
        
        results = cursor.fetchall()
        
        intakes = []
        for row in results:
            intakes.append({
                'id': row[0],
                'customer_id': row[1],
                'phone': row[2],
                'name': row[3],
                'address': row[4],
                'issue': row[5],
                'urgency': row[6],
                'visit_time': row[7],
                'intake_type': row[8],
                'created_at': row[9],
                'status': row[10] or 'new'
            })
        
        return intakes
    
    finally:
        conn.close()


def get_intake_by_id(intake_id: int) -> dict:
    """Get a specific intake with all details."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            SELECT 
                i.id, 
                c.id as customer_id,
                c.phone, 
                c.name, 
                c.address,
                i.issue, 
                i.urgency, 
                i.visit_time,
                i.intake_type,
                i.created_at,
                s.status,
                s.notes,
                s.contacted_date,
                s.scheduled_date,
                s.completed_date
            FROM intakes i
            JOIN customers c ON i.customer_id = c.id
            LEFT JOIN intake_status s ON i.id = s.intake_id
            WHERE i.id = ?
        ''', (intake_id,))
        
        result = cursor.fetchone()
        
        if not result:
            return None
        
        return {
            'id': result[0],
            'customer_id': result[1],
            'phone': result[2],
            'name': result[3],
            'address': result[4],
            'issue': result[5],
            'urgency': result[6],
            'visit_time': result[7],
            'intake_type': result[8],
            'created_at': result[9],
            'status': result[10] or 'new',
            'notes': result[11],
            'contacted_date': result[12],
            'scheduled_date': result[13],
            'completed_date': result[14]
        }
    
    finally:
        conn.close()


def update_intake_status(intake_id: int, status: str, notes: str = None, contacted_date: datetime = None, scheduled_date: datetime = None) -> bool:
    """Update intake status (new, contacted, scheduled, completed)."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            UPDATE intake_status 
            SET status = ?, notes = ?, contacted_date = ?, scheduled_date = ?, updated_at = CURRENT_TIMESTAMP
            WHERE intake_id = ?
        ''', (status, notes, contacted_date, scheduled_date, intake_id))
        
        conn.commit()
        logger.info(f"Intake {intake_id} status updated to: {status}")
        return True
    
    except Exception as e:
        logger.error(f"Error updating intake status: {e}")
        return False
    
    finally:
        conn.close()


def save_call_recording(customer_id: int, recording_url: str, transcription: str, summary: str, language: str = 'en') -> bool:
    """Save call recording and transcription."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO calls (customer_id, recording_url, transcription, summary, language)
            VALUES (?, ?, ?, ?, ?)
        ''', (customer_id, recording_url, transcription, summary, language))
        
        conn.commit()
        logger.info(f"Call recording saved for customer {customer_id}")
        return True
    
    except Exception as e:
        logger.error(f"Error saving call recording: {e}")
        return False
    
    finally:
        conn.close()


def save_photo(customer_id: int, url: str, analysis: str) -> bool:
    """Save photo and analysis."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO photos (customer_id, url, analysis)
            VALUES (?, ?, ?)
        ''', (customer_id, url, analysis))
        
        conn.commit()
        logger.info(f"Photo saved for customer {customer_id}")
        return True
    
    except Exception as e:
        logger.error(f"Error saving photo: {e}")
        return False
    
    finally:
        conn.close()


def get_stats() -> dict:
    """Get dashboard statistics."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Total customers
        cursor.execute('SELECT COUNT(*) FROM customers')
        total_customers = cursor.fetchone()[0]
        
        # Total intakes
        cursor.execute('SELECT COUNT(*) FROM intakes')
        total_intakes = cursor.fetchone()[0]
        
        # Urgent intakes
        cursor.execute('SELECT COUNT(*) FROM intakes WHERE urgency = "Immediate"')
        urgent_intakes = cursor.fetchone()[0]
        
        # New intakes (not contacted)
        cursor.execute('SELECT COUNT(*) FROM intake_status WHERE status = "new"')
        new_intakes = cursor.fetchone()[0]
        
        return {
            'total_customers': total_customers,
            'total_intakes': total_intakes,
            'urgent_intakes': urgent_intakes,
            'new_intakes': new_intakes
        }
    
    finally:
        conn.close()


if __name__ == '__main__':
    init_database()
    print("Database initialized!")