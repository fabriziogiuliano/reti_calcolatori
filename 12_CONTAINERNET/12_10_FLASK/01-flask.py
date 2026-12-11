import sys
import time

from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# A web server written with Flask (app.py) on h1, a client (curl) on h2.
#
#   h1 10.0.0.1 (Flask, port 5000) --- s1 --- h2 10.0.0.2 (curl)
net = Mininet(controller=None)

# 1. Devices
h1 = net.addHost('h1', ip=None)            # the web server
h2 = net.addHost('h2', ip=None)            # the client
s1 = net.addSwitch('s1', cls=OVSBridge)    # a plain L2 switch

# 2. Physical links
net.addLink(h1, s1)    # h1-eth0
net.addLink(h2, s1)    # h2-eth0

net.start()

# 3. IP configuration
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')

# 4. The Flask server on h1, in the background (&), with its log in /tmp/flask_h1.log.
# sys.executable is the Python of cn, which has Flask: the hosts would find another one.
h1.cmd(sys.executable + ' app.py > /tmp/flask_h1.log 2>&1 &')
time.sleep(2)    # the server needs a moment to start

# 5. HTTP requests from h2
print('*** GET /')
print(h2.cmd('curl -s http://10.0.0.1:5000/'))
print('*** GET /hello/h2')
print(h2.cmd('curl -s http://10.0.0.1:5000/hello/h2'))
print('*** POST /messages')
print(h2.cmd('curl -s -X POST -H "Content-Type: application/json"'
             ' -d \'{"text": "first message"}\' http://10.0.0.1:5000/messages'))
print('*** GET /messages')
print(h2.cmd('curl -s http://10.0.0.1:5000/messages'))

# Try:
#   h2 curl -i http://10.0.0.1:5000/hello/alice     (-i: the headers of the response too)
#   h2 curl -i http://10.0.0.1:5000/nothing         (a URL with no route: 404 NOT FOUND)
#   sh cat /tmp/flask_h1.log                        (one line per request: client IP, method, URL, status)
#   h1 ss -tnp                                      (the TCP connections of the server)
CLI(net)

# The server runs in the background: stop it, then the network
h1.cmd('kill %1')
net.stop()
