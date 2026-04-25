#!/bin/bash
# Launch Script for Sport Point Go (V1)

# Always run from the project root so relative imports and assets resolve consistently.
cd "$(dirname "$0")/.."

# Set PYTHONPATH to include the current directory for module resolution
export PYTHONPATH=$PYTHONPATH:.

# Check if streamlit is installed
if ! command -v streamlit &> /dev/null
then
    echo "Streamlit not found. Installing dependencies..."
    pip3 install -r requirements.txt
fi

# Run the app
echo "Launching Sport Point Go..."
streamlit run app.py
