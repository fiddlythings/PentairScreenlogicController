#!/bin/bash
# Pool Controller Web App Test Script

cd /Users/ward/Documents/Projects/Pentair/webapp

# Kill any existing server
pkill -f "python.*app.py" 2>/dev/null || true
sleep 2

# Start server in background
source ../venv/bin/activate
python app.py --host 10.1.1.172 --port 80 --web-port 8080 &
SERVER_PID=$!
sleep 8

echo "=== Running Tests ==="

echo -n "1. Get page: "
curl -s http://localhost:8080/ > /dev/null && echo "OK" || echo "FAIL"

echo -n "2. Get CSS: "
curl -s http://localhost:8080/static/css/style.css > /dev/null && echo "OK" || echo "FAIL"

echo -n "3. Get JS: "
curl -s http://localhost:8080/static/js/app.js > /dev/null && echo "OK" || echo "FAIL"

echo -n "4. Status API: "
curl -s http://localhost:8080/api/status | python3 -c "import sys,json; d=json.load(sys.stdin); print('OK' if d.get('connected') else 'FAIL')"

echo -n "5. Temperature API: "
curl -s http://localhost:8080/api/temperature | python3 -c "import sys,json; d=json.load(sys.stdin); print('OK' if d.get('pool') else 'FAIL')"

echo -n "6. Circuits API: "
curl -s http://localhost:8080/api/circuits | python3 -c "import sys,json; d=json.load(sys.stdin); print('OK' if len(d) > 0 else 'FAIL')"

echo -n "7. Toggle circuit: "
curl -s -X POST http://localhost:8080/api/circuit/503 -H "Content-Type: application/json" -d '{"state":true}' | python3 -c "import sys,json; d=json.load(sys.stdin); print('OK' if d.get('success') else 'FAIL')"

echo ""
echo "=== Tests Complete ==="

# Cleanup
kill $SERVER_PID 2>/dev/null
pkill -f "python.*app.py" 2>/dev/null || true
