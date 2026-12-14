# 02.7 A threaded static file server

A ready-to-use HTTP server for static files, for your projects: copy `static_server.py` as it is, no changes needed. It serves many clients **at the same time**.

The servers of the other labs (02_02, 02_03, 02_04, 02_05) use `http.server.HTTPServer`: it serves **one request at a time**. With many clients, or many parallel connections, the requests wait in a queue inside the server, and the delay looks like a network delay. Those servers are fine for their lab (they show one idea at a time), but do not use them to measure a network.

Only the Python standard library is needed (Python 3.7 or newer).

## Files

| File | What it does |
|---|---|
| `static_server.py` | Serves the files of a folder. One thread per connection (`ThreadingHTTPServer`), HTTP/1.0 or 1.1, optional CSV log of every request |
| `make_files.py` | Reads a CSV (`file,dimensione_byte`) and creates those files with random content: the data of your project, without putting it in the code |

## Usage

### Create the data

Write a CSV with one line per file (the name can contain subfolders):
```
file,dimensione_byte
big.bin,5000000
img/photo1.jpg,250000
```
```bash
python3 make_files.py --csv files.csv --out www
```
**Output**
```
2 files, 5250000 bytes in www
```
The content is random (`os.urandom`), written 1 MB at a time: even a very large file never sits in memory all at once.

### Start the server

```bash
python3 static_server.py --dir www
```
**Output**
```
Serving /home/student/project/www on http://0.0.0.0:8000 (HTTP/1.1) ...
```

| Option | What it does |
|---|---|
| `--dir` | the folder to publish (required) |
| `--port` | TCP port (default `8000`) |
| `--bind` | address to listen on (default `0.0.0.0`: all interfaces; `127.0.0.1`: this machine only) |
| `--http` | `1.1` (default): persistent connections, many requests on one TCP connection. `1.0`: the server closes the connection after every response |
| `--log` | CSV file: one line per request (see below) |

Stop it with Ctrl+C. If a client closes the connection in the middle of a download, the server goes on without printing a stack trace.

### The log

```bash
python3 static_server.py --dir www --log log.csv
```
```
timestamp,client_ip,path,status,bytes,duration_ms
2026-12-14T11:46:51.263,127.0.0.1,/a.txt,200,6,2.6
2026-12-14T11:46:51.264,127.0.0.1,/b.txt,200,6,0.3
2026-12-14T11:46:51.312,127.0.0.1,/nope,404,460,0.3
2026-12-14T11:46:57.772,127.0.0.1,/big.bin,200,5000000,2008.1
```
- `bytes`: the size of the response body (the `Content-Length` the server sends; for `HEAD` the size it *would* send).
- `duration_ms`: from the request to the last byte written by the server. The server writes into the TCP send buffer of the kernel, so for a large file this can be shorter than the download time seen by the client.
- If the file already exists, new lines go at the end.

---

## Why threads

Six clients download the same 5 MB file at the same time, each one at 1 MB/s (`curl --limit-rate 1M`: a slow client, or a slow link). One download alone takes 5 000 000 B / 1 048 576 B/s ≈ 4.8 s (curl measures 4.5 s: its rate limit is not exact).

The old server is `HTTPServer` + `SimpleHTTPRequestHandler` on the same folder: it is `02_03_PROXY_CACHE/origin_server.py` without the 2 s delay (to repeat the test: copy it, remove the `copyfile` method and use your `www` folder). The new one is `static_server.py`.

```bash
printf 'file,dimensione_byte\nbig.bin,5000000\n' > files.csv
python3 make_files.py --csv files.csv --out www
python3 static_server.py --dir www
```
In another terminal (`&` starts the 6 curl together, `wait` waits for all of them, `time` measures the whole thing):
```bash
time ( for i in 1 2 3 4 5 6; do curl -s --limit-rate 1M -o /dev/null -w "curl $i: %{time_total}s\n" http://localhost:8000/big.bin & done; wait )
```

**Results** (same machine, localhost):

| Server | Each download (s) | Total (s) |
|---|---|---|
| `HTTPServer` (one at a time) | 4.5, 5.5, 5.6, 7.6, 9.6, 9.6 | **9.6** |
| `static_server.py` (threads) | 4.5, 4.5, 4.5, 4.5, 4.5, 4.5 | **4.5** |

With threads all six downloads end together, in the time of one. With the old server they end one after the other: the clients were all ready at the same time, but the server answered them in a queue.

### Why not 6 × 5 = 30 s?

We expected the old server to take about 30 s: one client after the other, 5 s each. It takes 9.6 s, because of the TCP buffers of the kernel. The server does not wait for the client to *receive* the file: it only waits until the file is *written* into its socket. On localhost the send buffer (up to 4 MB, `sysctl net.ipv4.tcp_wmem`) and the receive buffer of the client (up to 32 MB, `net.ipv4.tcp_rmem`) take several MB. After about 1–2 s the rest of the 5 MB file fits in the buffers: the server thinks it is done and moves to the next client, while the previous client is still downloading.

With a file much larger than the buffers, the queue is clear. 20 MB at 4 MB/s, again about 5 s per download:
```bash
time ( for i in 1 2 3 4 5 6; do curl -s --limit-rate 4M -o /dev/null -w "curl $i: %{time_total}s\n" http://localhost:8000/big20.bin & done; wait )
```

| Server | Each download (s) | Total (s) |
|---|---|---|
| `HTTPServer` (one at a time) | 4.5, 8.0, 11.5, 15.0, 18.5, 22.0 | **22.0** |
| `static_server.py` (threads) | 4.5, 4.5, 4.5, 4.5, 4.5, 4.5 | **4.5** |

A new client every 3.5 s: the server is busy with one client for (20 MB − about 6 MB in the buffers) / 4 MB/s ≈ 3.5 s, while the others wait.

In both cases the lesson is the same: a single-threaded server adds a delay that grows with the number of clients, and from the client side it looks like a slow network.

---

## HTTP/1.0 and HTTP/1.1

`--http` sets the version of the server. Two URLs in the same curl command: with HTTP/1.1 curl reuses the connection, with HTTP/1.0 it opens a new one.

```bash
python3 static_server.py --dir www --http 1.0
curl -sv http://localhost:8000/a.txt http://localhost:8000/b.txt 2>&1 | grep -E '^< HTTP|Content-Length|close|shutting|Established|intact'
```
**Client output**
```
* Established connection to localhost (127.0.0.1 port 8000) from 127.0.0.1 port 33234
* HTTP 1.0, assume close after body
< HTTP/1.0 200 OK
< Content-Length: 6
* shutting down connection #0
* Established connection to localhost (127.0.0.1 port 8000) from 127.0.0.1 port 33238
* HTTP 1.0, assume close after body
< HTTP/1.0 200 OK
< Content-Length: 6
* shutting down connection #1
```
Two connections (client ports 33234 and 33238), each closed after one response.

```bash
python3 static_server.py --dir www --http 1.1
```
Same curl command:
```
* Established connection to localhost (127.0.0.1 port 8000) from 127.0.0.1 port 33242
< HTTP/1.1 200 OK
< Content-Length: 6
* Connection #0 to host localhost:8000 left intact
< HTTP/1.1 200 OK
< Content-Length: 6
* Connection #0 to host localhost:8000 left intact
```
One connection (`#0`) for both files.

There is no `Connection:` header in the responses: it is not needed. In HTTP/1.0 the default is to close, in HTTP/1.1 the default is to keep the connection open. `Content-Length` is always there: with a persistent connection it is the only way for the client to know where a response ends and the next one begins. (The exact text of the curl lines changes a little between curl versions: these are from curl 8.18.)
