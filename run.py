"""Start the RetrievAgent app.

Run this file to start the web app and the API on one server:

    python run.py
"""

import uvicorn

HOST = "127.0.0.1"
PORT = 8000

if __name__ == "__main__":
    uvicorn.run(
        "src.retrievagent_agentic_rag_copilot.main:app",
        host=HOST,
        port=PORT,
        reload=True,
    )
