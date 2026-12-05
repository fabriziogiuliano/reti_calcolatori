import time

from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

from buffer_link import BufferLink

setLogLevel('info')

# The network of 02-two-routers.py, with the same channels (BufferLink, see buffer_link.py):
#   LANs A, B, C:  1 Gbit/s, 1 ms of propagation delay
#   r1 - r2:       100 Mbit/s, 20 ms: the bottleneck
# but the buffer of each link sized for TCP Reno: buffer = BDP of the link, not 100 packets.
# Then an iperf TCP test (Reno) from h1 to h2, through the bottleneck.

# 1. Parameters of the links
LAN_BW = 1000      # Mbit/s
LAN_DELAY = 1      # ms, each way
CORE_BW = 100      # Mbit/s, r1 - r2
CORE_DELAY = 20    # ms, each way
PKT = 1514         # bytes of a full packet on the link: 1448 data + 32 TCP + 20 IP + 14 Ethernet

# RTT from h1 to h2 with the buffers empty (the optimistic one, only propagation):
# h1-s1, s1-r1, r1-r2, r2-s2, s2-h2 = 4 LAN links and the core link, there and back
rtt = 2 * (4 * LAN_DELAY + CORE_DELAY)    # ms

# Optimal buffer for Reno = BDP = rate x RTT, in packets (factor 1, see 12_1_PERFORMANCE, step 14)
lan_buffer = round(LAN_BW * 1e6 * rtt * 1e-3 / 8 / PKT)
core_buffer = round(CORE_BW * 1e6 * rtt * 1e-3 / 8 / PKT)
print(f'RTT {rtt} ms; buffer of the LAN links {lan_buffer} packets, of the core link {core_buffer} packets')

net = Mininet(controller=None)

# 2. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
r2 = net.addHost('r2', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)    # subnet A
s2 = net.addSwitch('s2', cls=OVSBridge)    # subnet B
s3 = net.addSwitch('s3', cls=OVSBridge)    # subnet C

# 3. Physical links, all BufferLink (interfaces named in this order, as in 02)
net.addLink(r1, s1, cls=BufferLink, bw=LAN_BW, delay=f'{LAN_DELAY}ms', buffer=lan_buffer)       # r1-eth0
net.addLink(r1, r2, cls=BufferLink, bw=CORE_BW, delay=f'{CORE_DELAY}ms', buffer=core_buffer)   # r1-eth1 - r2-eth0
net.addLink(r2, s2, cls=BufferLink, bw=LAN_BW, delay=f'{LAN_DELAY}ms', buffer=lan_buffer)       # r2-eth1
net.addLink(r2, s3, cls=BufferLink, bw=LAN_BW, delay=f'{LAN_DELAY}ms', buffer=lan_buffer)       # r2-eth2
net.addLink(h1, s1, cls=BufferLink, bw=LAN_BW, delay=f'{LAN_DELAY}ms', buffer=lan_buffer)       # h1-eth0
net.addLink(h2, s2, cls=BufferLink, bw=LAN_BW, delay=f'{LAN_DELAY}ms', buffer=lan_buffer)       # h2-eth0
net.addLink(h3, s3, cls=BufferLink, bw=LAN_BW, delay=f'{LAN_DELAY}ms', buffer=lan_buffer)       # h3-eth0

net.start()

# 4. IP configuration, as in 02-two-routers.py
r1.cmd('ip addr add 192.168.10.1/25 dev r1-eth0')
r1.cmd('ip addr add 192.168.10.225/30 dev r1-eth1')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

r2.cmd('ip addr add 192.168.10.226/30 dev r2-eth0')
r2.cmd('ip addr add 192.168.10.129/26 dev r2-eth1')
r2.cmd('ip addr add 192.168.10.193/27 dev r2-eth2')
r2.cmd('sysctl -w net.ipv4.ip_forward=1')

r1.cmd('ip route add 192.168.10.128/26 via 192.168.10.226')
r1.cmd('ip route add 192.168.10.192/27 via 192.168.10.226')
r2.cmd('ip route add 192.168.10.0/25 via 192.168.10.225')

h1.cmd('ip addr add 192.168.10.100/25 dev h1-eth0')
h1.cmd('ip route add default via 192.168.10.1')
h2.cmd('ip addr add 192.168.10.150/26 dev h2-eth0')
h2.cmd('ip route add default via 192.168.10.129')
h3.cmd('ip addr add 192.168.10.200/27 dev h3-eth0')
h3.cmd('ip route add default via 192.168.10.193')

# 5. TCP Reno on the hosts (each host has its own network namespace and its own setting)
h1.cmd('sysctl -w net.ipv4.tcp_congestion_control=reno')
h2.cmd('sysctl -w net.ipv4.tcp_congestion_control=reno')

# 6. RTT with the network empty: about 2 x (4 x 1 + 20) = 48 ms
print('*** ping h1 -> h2, network empty')
print(h1.cmd('ping -c 3 192.168.10.150'))

# 7. iperf TCP from h1 to h2, 30 s. With -R the server on h1 sends and the client on h2
#    receives: the throughput is measured at the receiver. Expected: a bit less than 100 Mbit/s
#    (1448 bytes of data in 1514 on the link: 95.6 Mbit/s at most).
h1.cmd('iperf -s > /dev/null &')
time.sleep(1)
print('*** iperf TCP Reno h1 -> h2, 30 s, measured at h2')
print(h2.cmd('iperf -c 192.168.10.100 -R -i 2 -t 30'))
h1.cmd('kill %iperf')

# 8. The buffer of the bottleneck: packets sent and dropped by r1 towards r2
print('*** buffer of r1 towards r2')
print(r1.cmd('tc -s qdisc show dev r1-eth1'))

# Try:
#   h1 iperf -s &
#   h2 iperf -c 192.168.10.100 -R -i 1 -t 30 &
#   h2 ping -c 20 192.168.10.100          (RTT under load: from 48 ms up to 48 + buffer / rate = 96 ms)
#   r1 tc -s qdisc show dev r1-eth1       (backlog: packets in the buffer now)
# Then change core_buffer: half the BDP (the link is not always full), 10 x the BDP (bufferbloat).
CLI(net)
net.stop()
