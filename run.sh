#!/bin/bash
echo "========================================"
echo "College RAG Chatbot - Startup Script"
echo "========================================"
echo

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Check if dependencies are installed
if ! python -c "import fastapi" 2>/dev/null; then
    echo "Installing dependencies..."
    pip install -r requirements.txt
fi

echo
echo "Starting server..."
echo "Access the application at: http://localhost:8000"
echo "Press Ctrl+C to stop the server"
echo

python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
