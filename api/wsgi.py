"""
WSGI entry point for Vercel deployment.
"""
import os
import sys

# Pastikan path ke project
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load .env di Vercel
from dotenv import load_dotenv
load_dotenv()

from app import app

# Vercel expects 'app' as the WSGI application
handler = app
