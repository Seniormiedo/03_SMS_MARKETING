"""
WebSocket Connection Manager for Real-time Updates
"""

import asyncio
import json
import logging
from typing import Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for real-time updates"""

    def __init__(self):
        # Active connections by job_id
        self.job_connections: dict[str, set[WebSocket]] = {}
        # All active connections
        self.active_connections: set[WebSocket] = set()
        # Connection metadata
        self.connection_metadata: dict[WebSocket, dict[str, str]] = {}

    async def connect(
        self,
        websocket: WebSocket,
        job_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ):
        """Accept a new WebSocket connection"""
        await websocket.accept()
        self.active_connections.add(websocket)

        # Store metadata
        self.connection_metadata[websocket] = {
            "job_id": job_id,
            "user_id": user_id,
            "connected_at": asyncio.get_event_loop().time(),
        }

        # Add to job-specific connections if job_id provided
        if job_id:
            if job_id not in self.job_connections:
                self.job_connections[job_id] = set()
            self.job_connections[job_id].add(websocket)

        logger.info(
            f"WebSocket connected: job_id={job_id}, user_id={user_id}, total_connections={len(self.active_connections)}"
        )

    async def subscribe_to_job(self, websocket: WebSocket, job_id: str):
        """Subscribe a WebSocket to job updates"""
        if job_id not in self.job_connections:
            self.job_connections[job_id] = set()
        self.job_connections[job_id].add(websocket)

        # Update metadata
        if websocket in self.connection_metadata:
            self.connection_metadata[websocket]["job_id"] = job_id

        logger.info(f"WebSocket subscribed to job {job_id}")

    async def unsubscribe_from_job(self, websocket: WebSocket, job_id: str):
        """Unsubscribe a WebSocket from job updates"""
        if job_id in self.job_connections:
            self.job_connections[job_id].discard(websocket)
            if not self.job_connections[job_id]:
                del self.job_connections[job_id]

        # Update metadata
        if websocket in self.connection_metadata:
            self.connection_metadata[websocket]["job_id"] = None

        logger.info(f"WebSocket unsubscribed from job {job_id}")

    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

            # Get metadata before removing
            metadata = self.connection_metadata.get(websocket, {})
            job_id = metadata.get("job_id")
            user_id = metadata.get("user_id")

            # Remove from job-specific connections
            if job_id and job_id in self.job_connections:
                self.job_connections[job_id].discard(websocket)
                if not self.job_connections[job_id]:  # Remove empty set
                    del self.job_connections[job_id]

            # Remove metadata
            self.connection_metadata.pop(websocket, None)

            logger.info(
                f"WebSocket disconnected: job_id={job_id}, user_id={user_id}, remaining_connections={len(self.active_connections)}"
            )

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send message to specific WebSocket connection"""
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            self.disconnect(websocket)

    async def broadcast_to_job(self, job_id: str, message: dict):
        """Send message to all connections subscribed to a specific job"""
        if job_id not in self.job_connections:
            logger.warning(f"No connections found for job_id: {job_id}")
            return

        connections = self.job_connections[
            job_id
        ].copy()  # Copy to avoid modification during iteration
        disconnected = []

        for websocket in connections:
            try:
                await websocket.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error broadcasting to job {job_id}: {e}")
                disconnected.append(websocket)

        # Clean up disconnected websockets
        for websocket in disconnected:
            self.disconnect(websocket)

        logger.info(
            f"Broadcasted to job {job_id}: {len(connections) - len(disconnected)} successful, {len(disconnected)} failed"
        )

    async def broadcast_to_all(self, message: dict):
        """Send message to all active connections"""
        connections = (
            self.active_connections.copy()
        )  # Copy to avoid modification during iteration
        disconnected = []

        for websocket in connections:
            try:
                await websocket.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error broadcasting to all: {e}")
                disconnected.append(websocket)

        # Clean up disconnected websockets
        for websocket in disconnected:
            self.disconnect(websocket)

        logger.info(
            f"Broadcasted to all: {len(connections) - len(disconnected)} successful, {len(disconnected)} failed"
        )

    def get_job_connection_count(self, job_id: str) -> int:
        """Get number of connections for a specific job"""
        return len(self.job_connections.get(job_id, set()))

    def get_total_connections(self) -> int:
        """Get total number of active connections"""
        return len(self.active_connections)

    def get_connection_stats(self) -> dict:
        """Get connection statistics"""
        job_stats = {
            job_id: len(connections)
            for job_id, connections in self.job_connections.items()
        }

        return {
            "total_connections": len(self.active_connections),
            "job_connections": job_stats,
            "jobs_with_connections": len(self.job_connections),
        }


# Global connection manager instance
connection_manager = ConnectionManager()
