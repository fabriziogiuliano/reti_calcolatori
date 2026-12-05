from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# Subnetting: the block 192.168.10.0/24 split into three subnets with different masks.
#
#   subnet   hosts needed   network             mask              router (gateway)   test host
#   A        100            192.168.10.0/25     255.255.255.128   192.168.10.1       h1 192.168.10.100
#   B        50             192.168.10.128/26   255.255.255.192   192.168.10.129     h2 192.168.10.150
#   C        20             192.168.10.192/27   255.255.255.224   192.168.10.193     h3 192.168.10.200
#
# 192.168.10.224/27 stays free. Each subnet is a switch with one test host; r1 joins them.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)    # subnet A
s2 = net.addSwitch('s2', cls=OVSBridge)    # subnet B
s3 = net.addSwitch('s3', cls=OVSBridge)    # subnet C

# 2. Physical links (interfaces are named r1-eth0, r1-eth1, ... in this order)
net.addLink(r1, s1)    # r1-eth0 - subnet A
net.addLink(r1, s2)    # r1-eth1 - subnet B
net.addLink(r1, s3)    # r1-eth2 - subnet C
net.addLink(h1, s1)    # h1-eth0
net.addLink(h2, s2)    # h2-eth0
net.addLink(h3, s3)    # h3-eth0

net.start()

# 3. IP configuration: address/prefix length = the mask of the subnet
r1.cmd('ip addr add 192.168.10.1/25 dev r1-eth0')      # first address of A
r1.cmd('ip addr add 192.168.10.129/26 dev r1-eth1')    # first address of B
r1.cmd('ip addr add 192.168.10.193/27 dev r1-eth2')    # first address of C
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

h1.cmd('ip addr add 192.168.10.100/25 dev h1-eth0')
h1.cmd('ip route add default via 192.168.10.1')
h2.cmd('ip addr add 192.168.10.150/26 dev h2-eth0')
h2.cmd('ip route add default via 192.168.10.129')
h3.cmd('ip addr add 192.168.10.200/27 dev h3-eth0')
h3.cmd('ip route add default via 192.168.10.193')

# The table of r1: one connected row per subnet, written by Linux from the masks
print(r1.cmd('ip route'))

# 4. Ping tests: each host to its gateway, then to the hosts of the other subnets
print('*** h1 -> gateway of A, h2, h3')
print(h1.cmd('ping -c1 192.168.10.1'))
print(h1.cmd('ping -c1 192.168.10.150'))
print(h1.cmd('ping -c1 192.168.10.200'))
print('*** h2 -> gateway of B, h3')
print(h2.cmd('ping -c1 192.168.10.129'))
print(h2.cmd('ping -c1 192.168.10.200'))
print('*** h3 -> gateway of C')
print(h3.cmd('ping -c1 192.168.10.193'))

# Try:
#   h1 ip addr show h1-eth0               (inet 192.168.10.100/25, brd 192.168.10.127)
#   h1 ip route                           (192.168.10.0/25 dev h1-eth0, default via 192.168.10.1)
#   r1 ip route get 192.168.10.150        (dev r1-eth1: subnet B)
#   h1 ping -c1 192.168.10.230            (no host in 192.168.10.224/27, the free block)
#   pingall does not work here: Mininet does not know the addresses we assign
CLI(net)
net.stop()
