from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import socket
import os

SERVICE_TYPE = os.environ.get("SERVICE_TYPE", "api")
PORT = int(os.environ.get("PORT", 8080))

PROFILES = {
    "api": {
        "service": "API Service",
        "role": "Handles business logic and HTTP requests",
        "stack": "Python / REST",
    },
    "db": {
        "service": "Database Service",
        "role": "Stores and retrieves persistent data",
        "stack": "Python / mock-SQL",
    },
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        profile = PROFILES.get(SERVICE_TYPE, PROFILES["api"])
        data = {
            **profile,
            "hostname": socket.gethostname(),
            "service_type": SERVICE_TYPE,
        }
        body = json.dumps(data, indent=2).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print(f"[{SERVICE_TYPE}][{socket.gethostname()}] {format % args}", flush=True)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    profile = PROFILES.get(SERVICE_TYPE, PROFILES["api"])
    print(
        f"[{profile['service']}] listening on :{PORT}  hostname={socket.gethostname()}",
        flush=True,
    )
    server.serve_forever()
