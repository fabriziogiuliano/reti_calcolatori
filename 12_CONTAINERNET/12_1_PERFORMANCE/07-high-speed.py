import time

from mininet.net import Containernet
from mininet.node import OVSBridge
from mininet.log import setLogLevel

from buffer_link import BufferLink

setLogLevel('info')

# An ultra-high-speed link: 10 Gbit/s, like a backbone link.
# iperf server on h2, iperf client on h1: the results go on the screen, no file is saved.
# Run it from this folder: sudo "$CONDA_PREFIX/bin/python" 07-high-speed.py
#
# At 10 Gbit/s the problem is the number of packets per second, not the bytes:
# 10 Gbit/s with packets of 1500 bytes = 830000 packets/s, each one a system call,
# a pass in the switches and in the qdiscs. One iperf flow stops at ~6 Gbit/s.
# With packets of 64000 bytes they are 19500/s: one flow fills the link.
MTU = 64000        # bytes; the veth interfaces accept up to 65535
link = 10000       # Mbit/s of the bottleneck
delay = 1          # ms each way: RTT 2 ms
buffer = 100       # packets of the buffer

# BDP = 10 Gbit/s x 2 ms = 2.5 MB = 39 packets of 64000 bytes
rtt = 2 * delay
bdp_bytes = link * 1e6 * rtt * 1e-3 / 8
print(f"BDP: {bdp_bytes / 1e6:.1f} MB = {bdp_bytes / MTU:.0f} packets of {MTU} bytes")

net = Containernet(controller=None)

h1 = net.addHost('h1', ip='10.0.0.1')
h2 = net.addHost('h2', ip='10.0.0.2')

s1 = net.addSwitch('s1', cls=OVSBridge)
s2 = net.addSwitch('s2', cls=OVSBridge)

net.addLink(h1, s1)
net.addLink(s1, s2, cls=BufferLink, bw=link, delay=f'{delay}ms', buffer=buffer)   # the bottleneck
net.addLink(s2, h2)

net.start()

# The MTU belongs to each interface, and must be the same along all the path
h1.cmd(f'ip link set dev h1-eth0 mtu {MTU}')
s1.cmd(f'ip link set dev s1-eth1 mtu {MTU}')
s1.cmd(f'ip link set dev s1-eth2 mtu {MTU}')
s2.cmd(f'ip link set dev s2-eth1 mtu {MTU}')
s2.cmd(f'ip link set dev s2-eth2 mtu {MTU}')
h2.cmd(f'ip link set dev h2-eth0 mtu {MTU}')

# one packet of MTU bytes goes from h1 to h2 without fragments (-M do: do not fragment)
# 63972 + 8 ICMP + 20 IP = 64000
print(h1.cmd(f'ping -c 3 -M do -s {MTU - 28} 10.0.0.2'))

# 1. UDP: the client sends 11 Gbit/s, more than the link.
#    -l: bytes of each datagram, as big as the MTU allows (on the server too, or it cuts them)
#    The server report at the end of the client output: what arrived, and the losses.
h2.cmd(f'iperf -s -u -l {MTU} -w 16M > /dev/null &')
time.sleep(1)
print('*** iperf UDP, 10 s, 11 Gbit/s on a link of 10 Gbit/s')
print(h1.cmd(f'iperf -c 10.0.0.2 -u -i 1 -t 10 -b 11g -l {MTU - 28}'))
h2.cmd('kill %1')

# 2. TCP: one flow, the congestion control finds the rate of the link by itself
h2.cmd('iperf -s > /dev/null &')
time.sleep(1)
print('*** iperf TCP, 10 s')
print(h1.cmd('iperf -c 10.0.0.2 -i 1 -t 10'))
h2.cmd('kill %1')

net.stop()

# Try: MTU = 1500 (the Ethernet one) and MTU = 9000 (jumbo frames): the same link, less throughput.
