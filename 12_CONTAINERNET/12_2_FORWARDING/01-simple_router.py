from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The simplest router: two hosts in two different networks,
# a class A network (10.0.0.0/8) and a class C network (192.168.1.0/24),
# and a router r1 in the middle.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)

# 2. Physical links
net.addLink(h1, r1)    # h1-eth0 - r1-eth0
net.addLink(h2, r1)    # h2-eth0 - r1-eth1

net.start()

# 3. IP configuration of each device
r1.cmd('ip addr add 10.0.0.254/8 dev r1-eth0')
r1.cmd('ip addr add 192.168.1.254/24 dev r1-eth1')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

h1.cmd('ip addr add 10.0.0.1/8 dev h1-eth0')
h1.cmd('ip route add default via 10.0.0.254')
h1.cmd('sysctl -w net.ipv4.ip_forward=0')

h2.cmd('ip addr add 192.168.1.1/24 dev h2-eth0')
h2.cmd('ip route add default via 192.168.1.254')
h2.cmd('sysctl -w net.ipv4.ip_forward=0')

print(r1.cmd('ip route'))
# Try:
#   h1 ping -c1 192.168.1.1
#   r1 ip route get 192.168.1.1
#   h1 ip route
CLI(net)
net.stop()
