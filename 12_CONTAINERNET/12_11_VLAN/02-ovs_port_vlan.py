from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The network of 01-port_vlan.py, with the same VLANs, built in another way:
#
#   01: kernel module bridge        one bridge for each VLAN
#   02: kernel module openvswitch   one bridge, and a tag on each port
#
#   VLAN 10: h1 10.0.0.1, h3 10.0.0.3
#   VLAN 20: h2 10.0.0.2, h4 10.0.0.4
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)    # the switch

# 2. Physical links (the ports of a switch start from eth1)
net.addLink(h1, s1)    # s1-eth1
net.addLink(h2, s1)    # s1-eth2
net.addLink(h3, s1)    # s1-eth3
net.addLink(h4, s1)    # s1-eth4

net.start()

# 3. The switch: the bridge is already there, with all the ports. Write the VLAN of each port
s1.cmd('ovs-vsctl set port s1-eth1 tag=10')    # h1 in VLAN 10
s1.cmd('ovs-vsctl set port s1-eth2 tag=20')    # h2 in VLAN 20
s1.cmd('ovs-vsctl set port s1-eth3 tag=10')    # h3 in VLAN 10
s1.cmd('ovs-vsctl set port s1-eth4 tag=20')    # h4 in VLAN 20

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
#   sh ovs-vsctl show                       (one bridge, the ports with their tag)
#   sh ovs-appctl fdb/show s1               (one MAC table, with the column VLAN)
#   sh ovs-ofctl dump-flows s1              (one rule, NORMAL: forward as a normal switch)
#   sh ovs-vsctl set port s1-eth2 tag=10    (move h2 to VLAN 10, without touching the cables)
#   h1 ping -c 3 10.0.0.2
CLI(net)
net.stop()
