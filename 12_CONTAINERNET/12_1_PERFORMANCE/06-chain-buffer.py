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
# tcp_server.py on h2, cwnd_probe.py on h1 (both in this folder), no mnexec and no CLI.
# Run it from this folder: sudo "$CONDA_PREFIX/bin/python" 06-chain-buffer.py

# The python of the conda env cn: the same one that runs this script,
# i.e. "$CONDA_PREFIX/bin/python" in the command above.
# Plain 'python' would not work inside h1 and h2: sudo removes conda from the PATH.
PYTHON = sys.executable

net = Containernet(controller=None)

h1 = net.addHost('h1', ip='10.0.0.1')
h2 = net.addHost('h2', ip='10.0.0.2')

s1 = net.addSwitch('s1', cls=OVSBridge)
s2 = net.addSwitch('s2', cls=OVSBridge)

# Experiment parameters: change these lines
l4_cc = "bbr"      # reno, cubic or bbr
link = 10          # Mbit/s of the bottleneck
delay = 20         # ms of propagation delay, each way: RTT = 2 x delay
MSS = 1000         # bytes of data per segment (fixed in cwnd_probe.py)
OVERHEAD = 66      # bytes of headers on the link: 12 Timestamps + 20 TCP + 20 IP + 14 Ethernet

# BDP = link x RTT, in segments of MSS + OVERHEAD bytes on the link
rtt = 2 * delay
bdp_seg = link * 1e6 * rtt * 1e-3 / ((MSS + OVERHEAD) * 8)

# Optimal buffer = factor x BDP: the smallest buffer that keeps the link always full.
# reno, cubic: after a loss cwnd goes from BDP + buffer to beta x (BDP + buffer); the link
#   stays full only if this is still >= BDP, i.e. buffer >= BDP x (1 - beta) / beta
#     reno  (beta 0.5): factor 1
#     cubic (beta 0.7): factor 0.43
# bbr: it does not cut cwnd at a loss; it keeps about BDP in flight and, to probe the
#   bandwidth, sends 25% more for one RTT: the buffer only has to hold that, factor 0.25.
#   This is a lower bound from an idealized model: measure it (we saw BBR use ~0.45 x BDP).
#   reno, cubic: the factor is computed; bbr: it is estimated, then measured.
#   The pacing gains of BBR in Linux: https://github.com/torvalds/linux/blob/master/net/ipv4/tcp_bbr.c
# Try also factor / 2 (the link is not always full) and factor x 20 (bufferbloat).
if l4_cc == "reno":
    factor = 1
elif l4_cc == "cubic":
    factor = 0.3 / 0.7
else:
    factor = 0.25
buffer_seg = round(factor * bdp_seg)
# Add loss=1 to the BufferLink for 1% random loss on the cable, besides the losses of the buffer.

net.addLink(h1, s1)
net.addLink(s1, s2, cls=BufferLink, bw=link, delay=f'{delay}ms', buffer=buffer_seg)   # the bottleneck
net.addLink(s2, h2)

net.start()

# no TSO/GSO on the hosts: one packet in the buffer = one TCP segment (see 04-chain-queue.py)
h1.cmd('ethtool -K h1-eth0 tso off gso off')
h2.cmd('ethtool -K h2-eth0 tso off gso off')

# the three qdiscs of the BufferLink: netem (delay, loss), tbf (rate), pfifo (buffer)
print(s1.cmd('tc qdisc show dev s1-eth2'))

# bbr is a kernel module: load it (the kernel is shared by all the hosts)
if l4_cc == "bbr":
    h1.cmd('modprobe tcp_bbr')

print("experiment info")
print("---------------")
print(f"TCP: {l4_cc}")
print(f"link: {link} Mbit/s, RTT: {rtt} ms")
print(f"BDP: {bdp_seg:.1f} segments [{link * 1e6 * rtt * 1e-3 / 8:.0f} bytes]")
print(f"buffer: {buffer_seg} segments = {factor:.2f} x BDP")
print(f"MSS: {MSS} bytes")

# 1. Server on h2, in the background (&): its output goes to server.log
#    (-u: write each line at once, otherwise kill would lose the buffered output)
h2.cmd(PYTHON + ' -u tcp_server.py > server.log 2>&1 &')
time.sleep(1)                    # give the server time to start listening

# 2. Client on h1: h1.cmd() waits until the client ends (30 s)

output_file = f"{l4_cc}_q{buffer_seg}_rtt{rtt}_link{link}.csv"
print(f'*** cwnd_probe.py running for 30 s, samples in {output_file}')

h1.cmd(PYTHON + f' cwnd_probe.py --cc {l4_cc} --time 30 --out {output_file} --ip 10.0.0.2 > /dev/null')

# 3. Stop the server (%1 = first background job of the shell of h2),
#    after 1 s: the time to print the bytes received
time.sleep(1)
h2.cmd('kill %1')
print(h2.cmd('cat server.log'))

net.stop()

# Then, as a normal user (conda activate cn):
#   python plot_all.py reno_q47_rtt40_link10.csv     (link, RTT and queue from the file name)
# While it runs, from another terminal: tc -s qdisc show dev s1-eth2
