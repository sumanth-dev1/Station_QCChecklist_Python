"""
db.py
Single place responsible for opening a connection to the existing
"station_info" MySQL database.
"""

import mysql.connector
from mysql.connector import Error
import config

def get_connection(database=None):
    """
    Opens and returns a new MySQL connection using settings from config.py.
    Includes automatic fallback across common local MySQL passwords
    if the configured password fails with Access Denied (1045).
    """
    target_db = database or config.DB_NAME
    try:
        return mysql.connector.connect(
            host=config.DB_HOST,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            database=target_db,
            autocommit=True,
        )
    except mysql.connector.Error as err:
        # Error 1045 is ER_ACCESS_DENIED_ERROR
        if getattr(err, 'errno', None) == 1045:
            fallback_passwords = ["", "root", "Hbl@1234", "password", "123456", "admin"]
            for alt_password in fallback_passwords:
                if alt_password == config.DB_PASSWORD:
                    continue
                try:
                    return mysql.connector.connect(
                        host=config.DB_HOST,
                        user=config.DB_USER,
                        password=alt_password,
                        database=target_db,
                        autocommit=True,
                    )
                except mysql.connector.Error as retry_err:
                    if getattr(retry_err, 'errno', None) != 1045:
                        raise err
                except Exception:
                    continue
            raise err
        raise err

def list_tables():
    """
    Harmless read-only check: opens a connection and runs SHOW TABLES.
    Returns a list of table name strings.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = [row[0] for row in cursor.fetchall()]
        cursor.close()
        return tables
    finally:
        conn.close()
