"""
Vercel Serverless entrypoint.

This file exposes the Flask `app` object so Vercel can serve it as a serverless function.
Configure `vercel.json` rewrites to send all paths to `/api/index`.
"""

from app import app


