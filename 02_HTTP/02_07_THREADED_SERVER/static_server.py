# A static file server that serves many clients at the same time (one thread per connection).
# Copy it into your project as it is.
# Usage: python3 static_server.py --dir www [--port 8000] [--bind 0.0.0.0] [--http 1.1] [--log log.csv]
import argparse
import datetime
import os
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser(description='Static HTTP file server, one thread per connection')
parser.add_argument('--dir', required=True, help='folder to publish')
parser.add_argument('--port', type=int, default=8000, help='TCP port (default 8000)')
parser.add_argument('--bind', default='0.0.0.0', help='address to listen on (default 0.0.0.0)')
parser.add_argument('--http', choices=['1.0', '1.1'], default='1.1', help='1.1: persistent connections, 1.0: close after each response')
parser.add_argument('--log', help='optional CSV file: one line per request')
args = parser.parse_args()

log_lock = threading.Lock()            # many threads write the same log file
if args.log and not os.path.exists(args.log):
    with open(args.log, 'w') as f:
        f.write('timestamp,client_ip,path,status,bytes,duration_ms\n')

class Handler(SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/' + args.http   # Content-Length is always sent by the base class

    def handle_one_request(self):            # called once per request
        self.start, self.status, self.size = time.monotonic(), None, 0
        try:
            super().handle_one_request()
        finally:                             # log also the requests the client did not finish
            if args.log and self.status is not None:
                ms = (time.monotonic() - self.start) * 1000
                now = datetime.datetime.now().isoformat(timespec='milliseconds')
                path = self.path.replace(',', '%2C')     # keep the CSV valid
                with log_lock, open(args.log, 'a') as f:
                    f.write(f'{now},{self.client_address[0]},{path},{self.status},{self.size},{ms:.1f}\n')

    def send_response(self, code, message=None):
        self.status = code                   # remember the status code for the log
        super().send_response(code, message)

    def send_header(self, keyword, value):
        if keyword.lower() == 'content-length':
            self.size = int(value)           # body size in bytes, for the log
        super().send_header(keyword, value)

class Server(ThreadingHTTPServer):
    daemon_threads = True                    # Ctrl+C does not wait for open connections

    def handle_error(self, request, client_address):
        # The client closed the connection in the middle: not our problem, no stack trace.
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)

handler = partial(Handler, directory=args.dir)
print(f'Serving {os.path.abspath(args.dir)} on http://{args.bind}:{args.port} (HTTP/{args.http}) ...', flush=True)
try:
    Server((args.bind, args.port), handler).serve_forever()
except KeyboardInterrupt:
    print('\nBye')
