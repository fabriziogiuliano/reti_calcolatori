from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The network of 03-trunk.py with Open vSwitch: one bridge for each switch,
# and the VLAN is a property of the port (tag, trunks).
#
#   VLAN 10: h1 10.0.0.1 (on s1), h3 10.0.0.3 (on s2)
#   VLAN 20: h2 10.0.0.2 (on s1), h4 10.0.0.4 (on s2)
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)
s2 = net.addSwitch('s2', cls=OVSBridge)

# 2. Physical links (the ports of a switch start from eth1)
net.addLink(h1, s1)    # s1-eth1
net.addLink(h2, s1)    # s1-eth2
net.addLink(h3, s2)    # s2-eth1
net.addLink(h4, s2)    # s2-eth2
net.addLink(s1, s2)    # s1-eth3 - s2-eth3, the trunk

net.start()

# 3. Switch s1: the VLAN of each port
s1.cmd('ovs-vsctl set port s1-eth1 tag=10')          # h1 in VLAN 10
s1.cmd('ovs-vsctl set port s1-eth2 tag=20')          # h2 in VLAN 20
s1.cmd('ovs-vsctl set port s1-eth3 trunks=10,20')    # trunk, VLANs 10 and 20

# 4. Switch s2, in the same way
s2.cmd('ovs-vsctl set port s2-eth1 tag=10')          # h3 in VLAN 10
s2.cmd('ovs-vsctl set port s2-eth2 tag=20')          # h4 in VLAN 20
s2.cmd('ovs-vsctl set port s2-eth3 trunks=10,20')    # trunk, VLANs 10 and 20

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
#   sh ovs-vsctl show                        (the ports with tag and trunks)
#   sh ovs-appctl fdb/show s1                (one MAC table, with the column VLAN)
#   h1 ping 10.0.0.3 > /dev/null &
#   sh tcpdump -n -e -c 4 -i s1-eth3 icmp    (on the trunk: 802.1Q, vlan 10, as in 03)
#   sh tcpdump -n -e -c 4 -i s1-eth1 icmp    (on the port of h1: no tag)
#   h1 kill %ping
#   sh ovs-vsctl set port s1-eth2 tag=10     (move h2 to VLAN 10)
#   h2 ping -c 3 10.0.0.1
CLI(net)
net.stop()
