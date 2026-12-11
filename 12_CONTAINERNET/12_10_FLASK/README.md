# 12.10 Flask

Kurose & Ross: Ch. 2, Sec. 2.2 (the Web and HTTP).

[Flask](https://flask.palletsprojects.com/) is a Python library to write a **web server** in a few lines: each function answers one URL. Here the server runs on a host of an emulated network, `h1`, and another host, `h2`, sends it HTTP requests with `curl`. The same pattern works for any exercise with a server and its clients: change `app.py`, keep the network.

![Topology of 01-flask](img/flask.svg)

| File | What it does |
|---|---|
| `app.py` | the web application: four routes, plain text and JSON |
| `01-flask.py` | the network of the figure; starts `app.py` on `h1`, sends four requests from `h2`, then the CLI |

## Before you start

Containernet installed as in [12_0_INSTALL](../12_0_INSTALL/). Then, once, Flask in the environment `cn`:

```bash
conda activate cn
pip install flask
```

## 1. Run it

From this folder (no controller: the switch is a plain L2 switch):

```bash
sudo "$CONDA_PREFIX/bin/python" 01-flask.py
```

The script gives the addresses, starts the server on `h1` in the background, then sends four requests from `h2`:

```
*** GET /
Hello from the Flask server on h1
*** GET /hello/h2
Hello h2, your IP address is 10.0.0.2
*** POST /messages
{"from":"10.0.0.2","text":"first message"}
*** GET /messages
[{"from":"10.0.0.2","text":"first message"}]
```

`10.0.0.2`: the server knows the IP address of the client, from the TCP connection.

## 2. The server: app.py

```python
app = Flask(__name__)

@app.route('/hello/<name>')
def hello(name):
    return 'Hello %s, your IP address is %s\n' % (name, request.remote_addr)

app.run(host='0.0.0.0', port=5000)
```

| Piece | What it does |
|---|---|
| `@app.route('/hello/<name>')` | this function answers the URL `/hello/...`; the part in `<>` becomes the parameter `name` |
| `methods=['POST']` | the route answers only this HTTP method (default: `GET`) |
| `request.remote_addr` | the IP address of the client |
| `request.get_json()` | the body of the request, read as JSON |
| `return text` | the body of the response, status `200 OK` |
| `return jsonify(obj), 201` | a JSON body, status `201 Created` |
| `app.run(host='0.0.0.0', port=5000)` | listen on all the interfaces of `h1`, TCP port 5000 |

A URL with no route gets `404 NOT FOUND`, written by Flask. `messages` is a Python list: it lives in the memory of the server and is lost when the server stops.

**How the script starts it.** On `h1`, in the background (`&`), with the output in a log file:

```python
h1.cmd(sys.executable + ' app.py > /tmp/flask_h1.log 2>&1 &')
```

`sys.executable` is the Python that runs the script, the one of `cn`, which has Flask. A plain `python` on the host would be the Python of the system, without Flask.

## 3. At the CLI

```
containernet> h2 curl -i http://10.0.0.1:5000/hello/alice
containernet> h2 curl -i http://10.0.0.1:5000/nothing
containernet> h2 curl -s -X POST -H "Content-Type: application/json" -d '{"text": "hi"}' http://10.0.0.1:5000/messages
containernet> sh cat /tmp/flask_h1.log
containernet> h1 ss -tnp
```

- `curl -i` shows the headers of the response too: `HTTP/1.1 200 OK`, `Server: Werkzeug/...`, `Content-Type: text/html; charset=utf-8`, `Content-Length`;
- `/nothing` has no route: `HTTP/1.1 404 NOT FOUND`;
- the POST adds a message: `GET /messages` now lists two;
- the log of the server has one line per request: client IP, time, request line, status code. The first line is a warning: the server of Flask is for development, not for a real site;
- `ss -tnp` shows `python` listening on `0.0.0.0:5000`.

**The packets.** In another terminal, on the port of `s1` towards `h1`:

```bash
sudo tcpdump -n -A -i s1-eth1 tcp port 5000
```

`-A` prints the content of the packets: the request and the response are plain text. With Wireshark, on `s1-eth1`: port 5000 is not the usual port of HTTP, so use **Decode As… → TCP port 5000 → HTTP**, then the display filter `http`.

## 4. Change it

Edit `app.py`, then run `01-flask.py` again. Some ideas:

- a route `GET /time` that answers with the time of the server;
- `DELETE /messages`: empty the list;
- `GET /messages/<int:i>`: one message, or `404` if `i` does not exist (`return jsonify(error='not found'), 404`);
- count the requests of each client IP and show them on `GET /stats`;
- a second client `h3`: add it in `01-flask.py` (host, link, address) and check that `/hello` shows its address.

## 5. Clean

At the end the script stops the server (`kill %1`: the first job in the background of `h1`) and the network. If the script stops in the middle, clean Mininet as usual:

```bash
sudo "$CONDA_PREFIX/bin/mn" -c
```
