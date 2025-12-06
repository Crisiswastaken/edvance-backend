#!/usr/bin/env python3
"""Set admin role for Firebase users."""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import firebase_admin
from firebase_admin import credentials, auth


def init_firebase():
    """Initialize Firebase Admin SDK."""
    try:
        firebase_admin.get_app()
        print("Firebase Admin SDK already initialized")
        return
    except ValueError:
        pass
    
    creds_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
    if not creds_path:
        print("Error: FIREBASE_CREDENTIALS_PATH not set in .env")
        sys.exit(1)
    
    if not os.path.exists(creds_path):
        print(f"Error: Credentials file not found: {creds_path}")
        sys.exit(1)
    
    cred = credentials.Certificate(creds_path)
    firebase_admin.initialize_app(cred)
    print("Firebase Admin SDK initialized\n")


def set_admin_role(email: str):
    """
    Set admin role for user by email.
    
    Args:
        email: User email address
    """
    try:
        user = auth.get_user_by_email(email)
        auth.set_custom_user_claims(user.uid, {'role': 'admin'})
        print(f"✓ Set admin role for {email}")
        print(f"  UID: {user.uid}")
    except auth.UserNotFoundError:
        print(f"✗ User not found: {email}")
    except Exception as e:
        print(f"✗ Failed for {email}: {e}")


def remove_admin_role(email: str):
    """
    Remove admin role from user by email.
    
    Args:
        email: User email address
    """
    try:
        user = auth.get_user_by_email(email)
        auth.set_custom_user_claims(user.uid, {'role': None})
        print(f"✓ Removed admin role from {email}")
        print(f"  UID: {user.uid}")
    except auth.UserNotFoundError:
        print(f"✗ User not found: {email}")
    except Exception as e:
        print(f"✗ Failed for {email}: {e}")


def check_admin_role(email: str):
    """
    Check if user has admin role.
    
    Args:
        email: User email address
    """
    try:
        user = auth.get_user_by_email(email)
        custom_claims = user.custom_claims or {}
        role = custom_claims.get('role')
        
        print(f"User: {email}")
        print(f"  UID: {user.uid}")
        print(f"  Role: {role or 'none'}")
        print(f"  Is Admin: {'Yes' if role == 'admin' else 'No'}")
    except auth.UserNotFoundError:
        print(f"✗ User not found: {email}")
    except Exception as e:
        print(f"✗ Failed for {email}: {e}")


def main():
    """Main entry point."""
    if len(sys.argv) < 3:
        print("Usage:")
        print("  Set admin role:    python set_admin_role.py set <email1> [email2] ...")
        print("  Remove admin role: python set_admin_role.py remove <email1> [email2] ...")
        print("  Check role:        python set_admin_role.py check <email1> [email2] ...")
        print("\nExamples:")
        print("  python set_admin_role.py set admin@example.com")
        print("  python set_admin_role.py remove user@example.com")
        print("  python set_admin_role.py check admin@example.com")
        sys.exit(1)
    
    init_firebase()
    
    action = sys.argv[1].lower()
    emails = sys.argv[2:]
    
    if action == 'set':
        for email in emails:
            set_admin_role(email)
            print()
    elif action == 'remove':
        for email in emails:
            remove_admin_role(email)
            print()
    elif action == 'check':
        for email in emails:
            check_admin_role(email)
            print()
    else:
        print(f"Error: Unknown action '{action}'")
        print("Valid actions: set, remove, check")
        sys.exit(1)


if __name__ == '__main__':
    main()
