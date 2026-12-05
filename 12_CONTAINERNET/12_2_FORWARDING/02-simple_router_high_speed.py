from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

from buffer_link import BufferLink

setLogLevel('info')

# The simplest router of 01-simple_router.py, with links of 10 Gbit/s:
# how fast can r1 forward?
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)

# 2. Physical links: 10 Gbit/s, 1 ms each way, a buffer of 1000 packets
# (see buffer_link.py and 12_1_PERFORMANCE, step 13)
BW = 10000    # Mbit/s
net.addLink(h1, r1, cls=BufferLink, bw=BW, delay='1ms', buffer=1000)    # h1-eth0 - r1-eth0
net.addLink(h2, r1, cls=BufferLink, bw=BW, delay='1ms', buffer=1000)    # h2-eth0 - r1-eth1

net.start()

# 3. MTU of each interface: 64000 bytes instead of 1500.
# The MTU belongs to the interface (ip link), not to the address (ip addr),
# and must be the same on both ends of each link.
# r1 does its work once per packet (look up the table, rewrite the header):
# big packets = few packets per second. One iperf flow fills 10 Gbit/s only with
# 64000 (with 1500 it stops at ~6 Gbit/s, with 9000 jumbo frames at ~8.4 Gbit/s).
# veth interfaces accept up to 65535; real Ethernet cards up to 9000 (jumbo frames).
MTU = 64000
r1.cmd(f'ip link set dev r1-eth0 mtu {MTU}')
r1.cmd(f'ip link set dev r1-eth1 mtu {MTU}')
h1.cmd(f'ip link set dev h1-eth0 mtu {MTU}')
h2.cmd(f'ip link set dev h2-eth0 mtu {MTU}')

# 4. IP configuration of each device (as in 01-simple_router.py)
r1.cmd('ip addr add 10.0.0.254/8 dev r1-eth0')
r1.cmd('ip addr add 192.168.1.254/24 dev r1-eth1')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

h1.cmd('ip addr add 10.0.0.1/8 dev h1-eth0')
h1.cmd('ip route add default via 10.0.0.254')

h2.cmd('ip addr add 192.168.1.1/24 dev h2-eth0')
h2.cmd('ip route add default via 192.168.1.254')

print(r1.cmd('ip route'))
# Try:
#   h1 ip link show h1-eth0                    (mtu 64000)
#   h1 ping -c1 -M do -s 63972 192.168.1.1     (63972 + 8 ICMP + 20 IP = 64000: passes without fragments)
#   h2 iperf -s -u -i 1 -l 64000 -w 16M &      (server -l: as big as the datagrams, or they are cut)
#   h1 iperf -c 192.168.1.1 -u -i 1 -t 10 -b 11g -l 63972
#   r1 ip -s link show r1-eth1                 (packets forwarded by r1)
# Then the same with MTU = 9000 and MTU = 1500 (iperf -l 8972 and 1472).
CLI(net)
net.stop()
