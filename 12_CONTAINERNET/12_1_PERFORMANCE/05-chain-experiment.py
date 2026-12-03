import sys
import time

from mininet.net import Containernet
from mininet.node import OVSBridge
from mininet.link import TCLink
from mininet.log import setLogLevel

setLogLevel('info')

# A chain like 04-chain-queue.py, but the experiment starts by itself:
# tcp_server.py on h2, cwnd_client.py on h1, no mnexec and no CLI.
# Run it from this folder: sudo "$CONDA_PREFIX/bin/python" 05-chain-experiment.py
LAB09 = '../../09_CONGESTION_CTL'

# The python of the conda env cn: the same one that runs this script,
# i.e. "$CONDA_PREFIX/bin/python" in the command above.
# Plain 'python' would not work inside h1 and h2: sudo removes conda from the PATH.
PYTHON = sys.executable

net = Containernet(controller=None)

h1 = net.addHost('h1', ip='10.0.0.1')
h2 = net.addHost('h2', ip='10.0.0.2')

s1 = net.addSwitch('s1', cls=OVSBridge)
s2 = net.addSwitch('s2', cls=OVSBridge)

# Delay and queue on two different links: max_queue_size is only the queue
# (with the delay on the same link, the packets in delay would take places too).
#
# The queue size is part of the experiment: try 1, 5, 10, 23, 50, with cubic and reno.
# BDP = 10 Mbit/s x 20 ms = 25 KB = about 23 segments of 1066 bytes on the link.
# After a loss cwnd goes from BDP + queue to beta x (BDP + queue): the link stays full
# only if this is still >= BDP, i.e. queue >= BDP x (1 - beta) / beta
#   reno  (beta 0.5): queue >= 23
#   cubic (beta 0.7): queue >= 10
# Smaller queue: lower throughput. Bigger queue: same throughput, higher RTT.
# Queue of 1: TCP sends bursts of 2-3 segments, the queue cannot hold them.
net.addLink(h1, s1, cls=TCLink, delay='10ms')               # only the delay: 10 ms each way, RTT 20 ms
net.addLink(s1, s2, cls=TCLink, bw=10, max_queue_size=10)   # bottleneck: 10 Mbit/s, queue of 10 packets
net.addLink(s2, h2)

net.start()

# no TSO/GSO: one packet in the queue = one TCP segment (see 04-chain-queue.py)
h1.cmd('ethtool -K h1-eth0 tso off gso off')
h2.cmd('ethtool -K h2-eth0 tso off gso off')
s1.cmd('ethtool -K s1-eth2 tso off gso off')
s2.cmd('ethtool -K s2-eth1 tso off gso off')

# 1. Server on h2, in the background (&): its output goes to server.log
#    (-u: write each line at once, otherwise kill would lose the buffered output)
h2.cmd(PYTHON + ' -u ' + LAB09 + '/tcp_server.py > server.log 2>&1 &')
time.sleep(1)                    # give the server time to start listening

# 2. Client on h1: h1.cmd() waits until the client ends (30 s)
print('*** cwnd_client.py running for 30 s, samples in cubic.csv')
h1.cmd(PYTHON + ' ' + LAB09 + '/cwnd_client.py --cc cubic --time 30 --out cubic.csv --ip 10.0.0.2 > /dev/null')

# 3. Stop the server (%1 = first background job of the shell of h2)
h2.cmd('kill %1')
print(h2.cmd('cat server.log'))

net.stop()

# Then, as a normal user (conda activate cn):
#   python ../../09_CONGESTION_CTL/plot_cwnd.py cubic.csv --link 10 --delay 20 --queue 10
