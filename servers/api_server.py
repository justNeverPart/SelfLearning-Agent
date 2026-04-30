#!/usr/bin/env python3
"""
Hermes Agent - FastAPI Web Server

Provides REST API interface for the Hermes AI agent.
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

# Import agent components
from src.agent.run_agent import Agent

# Configuration
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

# Initialize FastAPI app
app = FastAPI(
    title="Hermes Agent API",
    description="Self-learning AI Agent with tool execution capabilities",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agent
agent: Optional[Agent] = None


def get_agent() -> Agent:
    global agent
    if agent is None:
        agent = Agent()
    return agent


# Request/Response models
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = "default"
    max_iterations: Optional[int] = 10


class ChatResponse(BaseModel):
    response: str
    session_id: str
    iterations: int
    tools_used: List[str]


class HealthResponse(BaseModel):
    status: str
    version: str


@app.get("/health")
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(status="healthy", version="1.0.0")


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Chat with the Hermes agent.
    
    - **message**: The user's message
    - **session_id**: Optional session identifier for conversation continuity
    - **max_iterations**: Maximum number of agent iterations (default: 10)
    """
    try:
        ag = get_agent()
        
        # Run agent with the user message
        result = ag.run(
            user_message=request.message,
            session_id=request.session_id,
            max_iterations=request.max_iterations
        )
        
        return ChatResponse(
            response=result.get("response", ""),
            session_id=request.session_id,
            iterations=result.get("iterations", 0),
            tools_used=result.get("tools_used", [])
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sessions/{session_id}/history")
async def get_session_history(session_id: str) -> Dict[str, Any]:
    """Get conversation history for a session."""
    try:
        ag = get_agent()
        history = ag.get_session_history(session_id)
        return {"session_id": session_id, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str) -> Dict[str, str]:
    """Delete a conversation session."""
    try:
        ag = get_agent()
        ag.delete_session(session_id)
        return {"status": "deleted", "session_id": session_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tools")
async def list_tools() -> Dict[str, Any]:
    """List all available tools."""
    try:
        ag = get_agent()
        tools = ag.list_tools()
        return {"tools": tools}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def main():
    """Run the FastAPI server."""
    uvicorn.run(
        app,
        host=HOST,
        port=PORT,
        log_level="info"
    )


if __name__ == "__main__":
    main()
