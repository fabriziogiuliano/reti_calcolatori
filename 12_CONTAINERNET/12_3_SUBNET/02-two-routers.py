from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

from buffer_link import BufferLink

setLogLevel('info')

# Subnetting with two routers: the block 192.168.10.0/24 split into three LANs
# and one point-to-point link between r1 and r2, which needs only 2 addresses: a /30.
#
#   subnet     hosts needed   network             mask              router        test host
#   A          100            192.168.10.0/25     255.255.255.128   r1 .1         h1 192.168.10.100
#   B          50             192.168.10.128/26   255.255.255.192   r2 .129       h2 192.168.10.150
#   C          20             192.168.10.192/27   255.255.255.224   r2 .193       h3 192.168.10.200
#   r1 - r2    2              192.168.10.224/30   255.255.255.252   r1 .225, r2 .226
#
# 192.168.10.228 - 192.168.10.255 stay free. A is on r1; B and C are on r2.
#
# Links with fixed channels (BufferLink, see buffer_link.py):
#   LANs A, B, C:  1 Gbit/s, 1 ms of propagation delay, buffer of 100 packets
#   r1 - r2:       100 Mbit/s, 20 ms, buffer of 100 packets
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
r2 = net.addHost('r2', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)    # subnet A
s2 = net.addSwitch('s2', cls=OVSBridge)    # subnet B
s3 = net.addSwitch('s3', cls=OVSBridge)    # subnet C

# 2. Physical links (interfaces are named r1-eth0, r1-eth1, ... in this order)
net.addLink(r1, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # r1-eth0 - subnet A
net.addLink(r1, r2, cls=BufferLink, bw=100, delay='20ms', buffer=100)    # r1-eth1 - r2-eth0: the /30, no switch
net.addLink(r2, s2, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # r2-eth1 - subnet B
net.addLink(r2, s3, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # r2-eth2 - subnet C
net.addLink(h1, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # h1-eth0
net.addLink(h2, s2, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # h2-eth0
net.addLink(h3, s3, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # h3-eth0

net.start()

# 3. IP configuration: address/prefix length = the mask of the subnet
r1.cmd('ip addr add 192.168.10.1/25 dev r1-eth0')      # A
r1.cmd('ip addr add 192.168.10.225/30 dev r1-eth1')    # the /30: first address
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

r2.cmd('ip addr add 192.168.10.226/30 dev r2-eth0')    # the /30: second address
r2.cmd('ip addr add 192.168.10.129/26 dev r2-eth1')    # B
r2.cmd('ip addr add 192.168.10.193/27 dev r2-eth2')    # C
r2.cmd('sysctl -w net.ipv4.ip_forward=1')

# Each router knows only its connected subnets: the others need a static route
r1.cmd('ip route add 192.168.10.128/26 via 192.168.10.226')    # B, behind r2
r1.cmd('ip route add 192.168.10.192/27 via 192.168.10.226')    # C, behind r2
r2.cmd('ip route add 192.168.10.0/25 via 192.168.10.225')      # A, behind r1

h1.cmd('ip addr add 192.168.10.100/25 dev h1-eth0')
h1.cmd('ip route add default via 192.168.10.1')
h2.cmd('ip addr add 192.168.10.150/26 dev h2-eth0')
h2.cmd('ip route add default via 192.168.10.129')
h3.cmd('ip addr add 192.168.10.200/27 dev h3-eth0')
h3.cmd('ip route add default via 192.168.10.193')

# The tables of the routers: connected rows (from the masks) and static rows (via)
print('*** table of r1')
print(r1.cmd('ip route'))
print('*** table of r2')
print(r2.cmd('ip route'))

# 4. Ping tests
print('*** h1 -> r1 on the /30 (RTT ~4 ms), r2 on the /30 (~44 ms: the 20 ms link, there and back)')
print(h1.cmd('ping -c1 192.168.10.225'))
print(h1.cmd('ping -c1 192.168.10.226'))
print('*** h1 -> h2, h3 (two routers: ttl=62, RTT ~48 ms)')
print(h1.cmd('ping -c1 192.168.10.150'))
print(h1.cmd('ping -c1 192.168.10.200'))
print('*** h2 -> h3 (one router: ttl=63, RTT ~8 ms)')
print(h2.cmd('ping -c1 192.168.10.200'))

# Try:
#   r1 ip addr show r1-eth1               (inet 192.168.10.225/30 brd 192.168.10.227)
#   r1 ip route get 192.168.10.150        (via 192.168.10.226 dev r1-eth1)
#   h1 tracepath -n 192.168.10.150        (192.168.10.1, then 192.168.10.226, then h2)
#   r1 ip route del 192.168.10.192/27     (then h1 ping -c1 192.168.10.200: no route on r1)
CLI(net)
net.stop()
