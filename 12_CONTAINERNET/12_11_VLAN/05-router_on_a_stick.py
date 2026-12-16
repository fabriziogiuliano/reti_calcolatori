from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# Routing between VLANs with one cable to the router ("router on a stick").
# Each VLAN is a subnet, and r1 is the gateway of both, through the trunk.
#
#   VLAN 10: 10.0.10.0/24, h1 10.0.10.1, h2 10.0.10.2, gateway 10.0.10.254 (r1-eth0.10)
#   VLAN 20: 10.0.20.0/24, h3 10.0.20.1, h4 10.0.20.2, gateway 10.0.20.254 (r1-eth0.20)
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
s1 = net.addHost('s1', ip=None)    # the switch
r1 = net.addHost('r1', ip=None)    # the router

# 2. Physical links
net.addLink(h1, s1)    # s1-eth0
net.addLink(h2, s1)    # s1-eth1
net.addLink(h3, s1)    # s1-eth2
net.addLink(h4, s1)    # s1-eth3
net.addLink(s1, r1)    # s1-eth4 - r1-eth0, the trunk

net.start()

# 3. The switch: one bridge, four access ports and the trunk, as in 03
s1.cmd('ip link add br0 type bridge vlan_filtering 1 vlan_default_pvid 0')
s1.cmd('ip link set s1-eth0 master br0')
s1.cmd('ip link set s1-eth1 master br0')
s1.cmd('ip link set s1-eth2 master br0')
s1.cmd('ip link set s1-eth3 master br0')
s1.cmd('ip link set s1-eth4 master br0')
s1.cmd('ip link set br0 up')
s1.cmd('bridge vlan add dev s1-eth0 vid 10 pvid untagged')    # h1 in VLAN 10
s1.cmd('bridge vlan add dev s1-eth1 vid 10 pvid untagged')    # h2 in VLAN 10
s1.cmd('bridge vlan add dev s1-eth2 vid 20 pvid untagged')    # h3 in VLAN 20
s1.cmd('bridge vlan add dev s1-eth3 vid 20 pvid untagged')    # h4 in VLAN 20
s1.cmd('bridge vlan add dev s1-eth4 vid 10')                  # trunk, VLAN 10
s1.cmd('bridge vlan add dev s1-eth4 vid 20')                  # trunk, VLAN 20

# 4. The router: one physical interface, two sub-interfaces, one address in each VLAN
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

# 6. The table of the router and the ping tests
print('*** routing table of r1')
print(r1.cmd('ip route'))
print('*** h1 -> h2, same VLAN: ttl=64, r1 is not crossed')
print(h1.cmd('ping -c 3 10.0.10.2'))
print('*** h1 -> h3, VLAN 10 -> VLAN 20: ttl=63, through r1')
print(h1.cmd('ping -c 3 10.0.20.1'))

# Try:
#   h1 tracepath -n 10.0.20.1                (the router in the middle: 10.0.10.254)
#   h1 ping 10.0.20.1 > /dev/null &
#   r1 tcpdump -n -e -c 4 -i r1-eth0 icmp    (each packet twice: vlan 10 and vlan 20)
#   h1 kill %ping
#   r1 sysctl -w net.ipv4.ip_forward=0       (no more routing: the VLANs are isolated again)
#   h1 ping -c 3 10.0.20.1
CLI(net)
net.stop()
