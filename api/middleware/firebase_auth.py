"""Firebase Authentication middleware for FastAPI.

This module provides authentication and authorization for API endpoints
using Firebase ID tokens and admin role verification.
"""

import os
from typing import Optional
from fastapi import HTTPException, Header, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging

try:
    import firebase_admin
    from firebase_admin import credentials, auth
    FIREBASE_AVAILABLE = True
except ImportError:
    FIREBASE_AVAILABLE = False

logger = logging.getLogger(__name__)

# Security scheme for Swagger UI
security = HTTPBearer()


def init_firebase_admin():
    """
    Initialize Firebase Admin SDK.
    
    Raises:
        RuntimeError: If Firebase SDK not available or initialization fails
    """
    if not FIREBASE_AVAILABLE:
        raise RuntimeError(
            "Firebase Admin SDK not installed. "
            "Install with: pip install firebase-admin"
        )
    
    # Check if already initialized
    try:
        firebase_admin.get_app()
        logger.info("Firebase Admin SDK already initialized")
        return
    except ValueError:
        pass
    
    # Get credentials path from environment
    creds_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
    if not creds_path:
        raise RuntimeError(
            "FIREBASE_CREDENTIALS_PATH environment variable not set"
        )
    
    if not os.path.exists(creds_path):
        raise RuntimeError(
            f"Firebase credentials file not found: {creds_path}"
        )
    
    try:
        cred = credentials.Certificate(creds_path)
        
        # Get bucket name from environment
        bucket_name = os.getenv('FIREBASE_STORAGE_BUCKET')
        if bucket_name:
            firebase_admin.initialize_app(cred, {
                'storageBucket': bucket_name
            })
        else:
            firebase_admin.initialize_app(cred)
        
        logger.info("Firebase Admin SDK initialized successfully")
        
    except Exception as e:
        raise RuntimeError(f"Failed to initialize Firebase Admin SDK: {e}")


async def verify_firebase_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    Verify Firebase ID token from Authorization header.
    
    Args:
        credentials: HTTP Authorization credentials
        
    Returns:
        Dictionary with user information:
        {
            "uid": "user_abc123",
            "email": "admin@example.com",
            "email_verified": True
        }
        
    Raises:
        HTTPException: 401 if token invalid or missing
    """
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "authentication_failed",
                "message": "Missing authorization token",
                "details": {
                    "hint": "Include 'Authorization: Bearer <firebase_id_token>' header"
                }
            }
        )
    
    token = credentials.credentials
    
    try:
        # Verify token with Firebase
        decoded_token = auth.verify_id_token(token)
        
        # Extract user information
        return {
            "uid": decoded_token['uid'],
            "email": decoded_token.get('email'),
            "email_verified": decoded_token.get('email_verified', False),
            "custom_claims": decoded_token.get('custom_claims', {})
        }
        
    except auth.InvalidIdTokenError as e:
        logger.warning(f"Invalid Firebase ID token: {e}")
        raise HTTPException(
            status_code=401,
            detail={
                "error": "authentication_failed",
                "message": "Invalid or expired Firebase ID token",
                "details": {
                    "hint": "Token may have expired. Request a new token from Firebase Auth."
                }
            }
        )
    except Exception as e:
        logger.error(f"Token verification failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=401,
            detail={
                "error": "authentication_failed",
                "message": f"Token verification failed: {str(e)}"
            }
        )


async def verify_admin_role(
    user_info: dict = Depends(verify_firebase_token)
) -> dict:
    """
    Verify that user has admin role in custom claims.
    
    Args:
        user_info: User information from token verification
        
    Returns:
        User information dictionary
        
    Raises:
        HTTPException: 403 if user does not have admin role
    """
    custom_claims = user_info.get('custom_claims', {})
    user_role = custom_claims.get('role')
    
    if user_role != 'admin':
        logger.warning(
            f"User {user_info['uid']} attempted access without admin role"
        )
        raise HTTPException(
            status_code=403,
            detail={
                "error": "authorization_failed",
                "message": "User does not have admin role",
                "details": {
                    "user_id": user_info['uid'],
                    "email": user_info.get('email'),
                    "required_role": "admin",
                    "user_roles": [user_role] if user_role else []
                }
            }
        )
    
    logger.info(f"Admin user authenticated: {user_info['uid']}")
    return user_info


# Dependency for routes requiring admin authentication
RequireAdmin = Depends(verify_admin_role)
