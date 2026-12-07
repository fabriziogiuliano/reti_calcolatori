from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel
from buffer_link import BufferLink

setLogLevel('info')

# Two routers, static routes, longest prefix match.
# h1, h2 are on r1; h3 is on r2.
# r1 sends all of 10.0.0.0/16 to r2, but 10.0.2.0/24 (h2) is connected to r1.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
r2 = net.addHost('r2', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)

# 2. Physical links (interfaces are named r1-eth0, r1-eth1, ... in this order)
net.addLink(h1, r1, cls=BufferLink)    # h1-eth0 - r1-eth0
net.addLink(h2, r1)    # h2-eth0 - r1-eth1
net.addLink(h3, r2)    # h3-eth0 - r2-eth0
net.addLink(r1, r2)    # r1-eth2 - r2-eth1

net.start()

# 3. IP configuration of each device
r1.cmd('ip addr add 10.0.1.254/24 dev r1-eth0')
r1.cmd('ip addr add 10.0.2.254/24 dev r1-eth1')
r1.cmd('ip addr add 192.168.12.1/30 dev r1-eth2')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')
r1.cmd('ip route add 10.0.0.0/16 via 192.168.12.2')   # overlaps with 10.0.2.0/24

r2.cmd('ip addr add 10.0.3.254/24 dev r2-eth0')
r2.cmd('ip addr add 192.168.12.2/30 dev r2-eth1')
r2.cmd('sysctl -w net.ipv4.ip_forward=1')
r2.cmd('ip route add 10.0.0.0/16 via 192.168.12.1')   # the way back

h1.cmd('ip addr add 10.0.1.1/24 dev h1-eth0')
h1.cmd('ip route add default via 10.0.1.254')
h2.cmd('ip addr add 10.0.2.1/24 dev h2-eth0')
h2.cmd('ip route add default via 10.0.2.254')
h3.cmd('ip addr add 10.0.3.1/24 dev h3-eth0')
h3.cmd('ip route add default via 10.0.3.254')

print(r1.cmd('ip route'))
# Try:
#   r1 ip route get 10.0.2.1     (/24 and /16 match: the /24 wins, dev r1-eth1)
#   r1 ip route get 10.0.3.1     (only the /16 matches: via 192.168.12.2)
#   h1 ping -c1 10.0.2.1         (ttl=63: one router)
#   h1 ping -c1 10.0.3.1         (ttl=62: two routers)
CLI(net)
net.stop()
