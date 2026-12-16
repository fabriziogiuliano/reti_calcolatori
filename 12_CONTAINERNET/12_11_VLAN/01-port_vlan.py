from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# Port-based VLANs: one physical switch that works as two separate switches.
#
#   VLAN 10: h1 10.0.0.1, h3 10.0.0.3
#   VLAN 20: h2 10.0.0.2, h4 10.0.0.4
#
# All the hosts are in the same subnet on purpose: only the VLANs keep them apart.
# s1 is a Linux machine used as a switch: one bridge for each VLAN.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
s1 = net.addHost('s1', ip=None)    # the switch

# 2. Physical links
net.addLink(h1, s1)    # s1-eth0
net.addLink(h2, s1)    # s1-eth1
net.addLink(h3, s1)    # s1-eth2
net.addLink(h4, s1)    # s1-eth3

net.start()

# 3. The switch: one bridge for each VLAN, and each port in its bridge
s1.cmd('ip link add brvlan10 type bridge')
s1.cmd('ip link add brvlan20 type bridge')
s1.cmd('ip link set s1-eth0 master brvlan10')    # h1 in VLAN 10
s1.cmd('ip link set s1-eth1 master brvlan20')    # h2 in VLAN 20
s1.cmd('ip link set s1-eth2 master brvlan10')    # h3 in VLAN 10
s1.cmd('ip link set s1-eth3 master brvlan20')    # h4 in VLAN 20
s1.cmd('ip link set brvlan10 up')
s1.cmd('ip link set brvlan20 up')

# 4. IP configuration of the hosts
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')
h3.cmd('ip addr add 10.0.0.3/24 dev h3-eth0')
h4.cmd('ip addr add 10.0.0.4/24 dev h4-eth0')

# 5. Ping tests
print('*** h1 -> h3, same VLAN (10): it works')
print(h1.cmd('ping -c 3 10.0.0.3'))
print('*** h2 -> h4, same VLAN (20): it works')
print(h2.cmd('ping -c 3 10.0.0.4'))
print('*** h1 -> h2, VLAN 10 -> VLAN 20: it fails')
print(h1.cmd('ping -c 3 10.0.0.2'))

# Try:
#   s1 bridge link                              (the ports and their bridge)
#   s1 bridge fdb show br brvlan10 dynamic      (the MAC addresses learned in VLAN 10)
#   h1 ip neigh                                 (10.0.0.2 FAILED: the ARP request got no reply)
#   s1 ip link set s1-eth1 master brvlan10      (move h2 to VLAN 10, without touching the cables)
#   h1 ping -c 3 10.0.0.2
CLI(net)
net.stop()
