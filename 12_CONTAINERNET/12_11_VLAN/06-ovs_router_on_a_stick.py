from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The network of 05-router_on_a_stick.py with Open vSwitch: s1 is an OVS bridge with
# tag and trunks on the ports. r1 is the same Linux router as in 05.
#
#   VLAN 10: 10.0.10.0/24, h1 10.0.10.1, h2 10.0.10.2, gateway 10.0.10.254 (r1-eth0.10)
#   VLAN 20: 10.0.20.0/24, h3 10.0.20.1, h4 10.0.20.2, gateway 10.0.20.254 (r1-eth0.20)
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
r1 = net.addHost('r1', ip=None)            # the router
s1 = net.addSwitch('s1', cls=OVSBridge)    # the switch

# 2. Physical links (the ports of a switch start from eth1)
net.addLink(h1, s1)    # s1-eth1
net.addLink(h2, s1)    # s1-eth2
net.addLink(h3, s1)    # s1-eth3
net.addLink(h4, s1)    # s1-eth4
net.addLink(s1, r1)    # s1-eth5 - r1-eth0, the trunk

net.start()

# 3. The switch: the VLAN of each port
s1.cmd('ovs-vsctl set port s1-eth1 tag=10')          # h1 in VLAN 10
s1.cmd('ovs-vsctl set port s1-eth2 tag=10')          # h2 in VLAN 10
s1.cmd('ovs-vsctl set port s1-eth3 tag=20')          # h3 in VLAN 20
s1.cmd('ovs-vsctl set port s1-eth4 tag=20')          # h4 in VLAN 20
s1.cmd('ovs-vsctl set port s1-eth5 trunks=10,20')    # trunk, VLANs 10 and 20

# 4. The router, as in 05: two sub-interfaces, one address in each VLAN
r1.cmd('ip link add link r1-eth0 name r1-eth0.10 type vlan id 10')
r1.cmd('ip link add link r1-eth0 name r1-eth0.20 type vlan id 20')
r1.cmd('ip link set r1-eth0.10 up')
r1.cmd('ip link set r1-eth0.20 up')
r1.cmd('ip addr add 10.0.10.254/24 dev r1-eth0.10')
r1.cmd('ip addr add 10.0.20.254/24 dev r1-eth0.20')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

# 5. IP configuration of the hosts
h1.cmd('ip addr add 10.0.10.1/24 dev h1-eth0')
h1.cmd('ip route add default via 10.0.10.254')
h2.cmd('ip addr add 10.0.10.2/24 dev h2-eth0')
h2.cmd('ip route add default via 10.0.10.254')
h3.cmd('ip addr add 10.0.20.1/24 dev h3-eth0')
h3.cmd('ip route add default via 10.0.20.254')
h4.cmd('ip addr add 10.0.20.2/24 dev h4-eth0')
h4.cmd('ip route add default via 10.0.20.254')

# 6. Ping tests
print('*** h1 -> h2, same VLAN: ttl=64, r1 is not crossed')
print(h1.cmd('ping -c 3 10.0.10.2'))
print('*** h1 -> h3, VLAN 10 -> VLAN 20: ttl=63, through r1')
print(h1.cmd('ping -c 3 10.0.20.1'))

# Try:
#   sh ovs-vsctl show                        (tag on the ports of the hosts, trunks on s1-eth5)
#   sh ovs-appctl fdb/show s1                (the MAC of r1 is there twice, in VLAN 10 and in VLAN 20)
#   h1 ping 10.0.20.1 > /dev/null &
#   r1 tcpdump -n -e -c 4 -i r1-eth0 icmp    (each packet twice: vlan 10 and vlan 20, as in 05)
#   h1 kill %ping
CLI(net)
net.stop()
