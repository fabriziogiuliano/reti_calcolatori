from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# VLANs over two switches: one cable between them (the trunk) carries both VLANs.
# On the trunk each frame has an 802.1Q tag with the number of its VLAN.
#
#   VLAN 10: h1 10.0.0.1 (on s1), h3 10.0.0.3 (on s2)
#   VLAN 20: h2 10.0.0.2 (on s1), h4 10.0.0.4 (on s2)
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
s1 = net.addHost('s1', ip=None)    # a switch
s2 = net.addHost('s2', ip=None)    # a switch

# 2. Physical links
net.addLink(h1, s1)    # s1-eth0
net.addLink(h2, s1)    # s1-eth1
net.addLink(h3, s2)    # s2-eth0
net.addLink(h4, s2)    # s2-eth1
net.addLink(s1, s2)    # s1-eth2 - s2-eth2, the trunk

net.start()

# 3. Switch s1
# The trunk port, split in two: .10 adds and removes tag 10, .20 adds and removes tag 20
s1.cmd('ip link add link s1-eth2 name s1-eth2.10 type vlan id 10')
s1.cmd('ip link add link s1-eth2 name s1-eth2.20 type vlan id 20')
s1.cmd('ip link set s1-eth2.10 up')
s1.cmd('ip link set s1-eth2.20 up')
# One bridge for each VLAN
s1.cmd('ip link add brvlan10 type bridge')
s1.cmd('ip link add brvlan20 type bridge')
s1.cmd('ip link set s1-eth0 master brvlan10')       # h1 in VLAN 10
s1.cmd('ip link set s1-eth2.10 master brvlan10')    # trunk, VLAN 10
s1.cmd('ip link set s1-eth1 master brvlan20')       # h2 in VLAN 20
s1.cmd('ip link set s1-eth2.20 master brvlan20')    # trunk, VLAN 20
s1.cmd('ip link set brvlan10 up')
s1.cmd('ip link set brvlan20 up')

# 4. Switch s2, in the same way
s2.cmd('ip link add link s2-eth2 name s2-eth2.10 type vlan id 10')
s2.cmd('ip link add link s2-eth2 name s2-eth2.20 type vlan id 20')
s2.cmd('ip link set s2-eth2.10 up')
s2.cmd('ip link set s2-eth2.20 up')
s2.cmd('ip link add brvlan10 type bridge')
s2.cmd('ip link add brvlan20 type bridge')
s2.cmd('ip link set s2-eth0 master brvlan10')       # h3 in VLAN 10
s2.cmd('ip link set s2-eth2.10 master brvlan10')    # trunk, VLAN 10
s2.cmd('ip link set s2-eth1 master brvlan20')       # h4 in VLAN 20
s2.cmd('ip link set s2-eth2.20 master brvlan20')    # trunk, VLAN 20
s2.cmd('ip link set brvlan10 up')
s2.cmd('ip link set brvlan20 up')

# 5. IP configuration of the hosts
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')
h3.cmd('ip addr add 10.0.0.3/24 dev h3-eth0')
h4.cmd('ip addr add 10.0.0.4/24 dev h4-eth0')

# 6. Ping tests
print('*** h1 -> h3, VLAN 10 through the trunk: it works')
print(h1.cmd('ping -c 3 10.0.0.3'))
print('*** h2 -> h4, VLAN 20 through the trunk: it works')
print(h2.cmd('ping -c 3 10.0.0.4'))
print('*** h1 -> h4, VLAN 10 -> VLAN 20: it fails')
print(h1.cmd('ping -c 3 10.0.0.4'))

# Try:
#   h1 ping 10.0.0.3 > /dev/null &
#   s1 tcpdump -n -e -c 4 -i s1-eth2 icmp    (on the trunk: 802.1Q, vlan 10)
#   s1 tcpdump -n -e -c 4 -i s1-eth0 icmp    (on the port of h1: no tag)
#   h1 kill %ping
#   s1 ip -d link show s1-eth2.10            (vlan protocol 802.1Q id 10)
CLI(net)
net.stop()
