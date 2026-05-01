import csv
import os
import hashlib
from datetime import datetime

# Path to users CSV file
USERS_CSV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'users.csv')

def hash_password(password):
    """Hash a password for storing."""
    # In a production environment, you would use a more secure method like bcrypt
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(stored_password, provided_password):
    """Verify a stored password against one provided by user."""
    # For this simple example, we're assuming passwords are stored in plaintext
    # In a real application, you would hash the provided password and compare hashes
    return stored_password == provided_password

def get_user(username):
    """Get user details from CSV file."""
    try:
        with open(USERS_CSV_FILE, mode='r', newline='', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                if row['username'] == username:
                    return row
        return None
    except Exception as e:
        print(f"Error getting user: {str(e)}")
        return None

def authenticate_user(username, password):
    """Authenticate a user."""
    user = get_user(username)
    if user and verify_password(user['password'], password):
        return user
    return None

def register_user(username, email, password, role):
    """Register a new user."""
    # Check if username already exists
    if get_user(username):
        return False, "Username already exists"

    try:
        # Check if the CSV file exists, if not create it with headers
        file_exists = os.path.isfile(USERS_CSV_FILE)
        
        with open(USERS_CSV_FILE, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            
            # Write headers if file is new
            if not file_exists:
                writer.writerow(['username', 'email', 'password', 'role'])
            
            # Write user data
            # In a production environment, you would hash the password
            writer.writerow([username, email, password, role])
        
        return True, "User registered successfully"
    except Exception as e:
        print(f"Error registering user: {str(e)}")
        return False, f"Error: {str(e)}"

def get_all_users():
    """Get all users from the CSV file."""
    try:
        users = []
        with open(USERS_CSV_FILE, mode='r', newline='', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                # Don't return passwords in this list for security
                user_data = {
                    'username': row['username'],
                    'email': row['email'],
                    'role': row['role']
                }
                users.append(user_data)
        return users
    except Exception as e:
        print(f"Error getting users: {str(e)}")
        return []