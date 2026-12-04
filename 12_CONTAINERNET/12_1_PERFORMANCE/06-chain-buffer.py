import sys
import time

from mininet.net import Containernet
from mininet.node import OVSBridge
from mininet.log import setLogLevel

from buffer_link import BufferLink

setLogLevel('info')

# The experiment of 05-chain-experiment.py, with the bottleneck made by a BufferLink
# (buffer_link.py): propagation delay and buffer of the router on the same link,
# kept apart as in a real network. buffer = packets of the buffer, nothing else.
# tcp_server.py on h2, cwnd_client.py on h1, no mnexec and no CLI.
# Run it from this folder: sudo "$CONDA_PREFIX/bin/python" 06-chain-buffer.py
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

# The buffer size is part of the experiment: try 1, 5, 10, 23, 50, with cubic and reno.
# BDP = 10 Mbit/s x 20 ms = 25 KB = about 23 segments of 1066 bytes on the link.
# After a loss cwnd goes from BDP + buffer to beta x (BDP + buffer): the link stays full
# only if this is still >= BDP, i.e. buffer >= BDP x (1 - beta) / beta
#   reno  (beta 0.5): buffer >= 23
#   cubic (beta 0.7): buffer >= 10
# Smaller buffer: lower throughput. Bigger buffer: same throughput, higher RTT.
# Buffer of 1: TCP sends bursts of 2-3 segments, the buffer cannot hold them.
# Add loss=1 for 1% random loss on the cable (as in a TCLink), besides the losses of the buffer.
net.addLink(h1, s1)
net.addLink(s1, s2, cls=BufferLink, bw=10, delay='10ms', buffer=10)   # 10 Mbit/s, 10 ms each way (RTT 20 ms), buffer of 10 packets
net.addLink(s2, h2)

net.start()

# no TSO/GSO on the hosts: one packet in the buffer = one TCP segment (see 04-chain-queue.py)
h1.cmd('ethtool -K h1-eth0 tso off gso off')
h2.cmd('ethtool -K h2-eth0 tso off gso off')

# the three qdiscs of the BufferLink: netem (delay, loss), tbf (rate), pfifo (buffer)
print(s1.cmd('tc qdisc show dev s1-eth2'))

# 1. Server on h2, in the background (&): its output goes to server.log
#    (-u: write each line at once, otherwise kill would lose the buffered output)
h2.cmd(PYTHON + ' -u ' + LAB09 + '/tcp_server.py > server.log 2>&1 &')
time.sleep(1)                    # give the server time to start listening

# 2. Client on h1: h1.cmd() waits until the client ends (30 s)
l4_cc="reno"
print(f'*** cwnd_client.py running for 30 s, samples in {l4_cc}_buffer.csv')

h1.cmd(PYTHON + ' ' + LAB09 + f'/cwnd_client.py --cc {l4_cc} --time 30 --out {l4_cc}_buffer.csv --ip 10.0.0.2 > /dev/null')

# 3. Stop the server (%1 = first background job of the shell of h2),
#    after 1 s: the time to print the bytes received
time.sleep(1)
h2.cmd('kill %1')
print(h2.cmd('cat server.log'))

net.stop()

# Then, as a normal user (conda activate cn):
#   python ../../09_CONGESTION_CTL/plot_cwnd.py cubic_buffer.csv --link 10 --delay 20 --queue 10
# While it runs, from another terminal: tc -s qdisc show dev s1-eth2
