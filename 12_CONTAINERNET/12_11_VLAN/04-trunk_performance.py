import time

from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

from buffer_link import BufferLink

setLogLevel('info')

# The network of 03-router_on_a_stick.py with real channels (BufferLink, see buffer_link.py):
#   hosts - s1:  1 Gbit/s, 1 ms
#   s1 - r1:     100 Mbit/s, 10 ms, the trunk
# Traffic inside a VLAN stays in s1; traffic between VLANs crosses the trunk twice.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
h4 = net.addHost('h4', ip=None)
s1 = net.addHost('s1', ip=None)    # the switch
r1 = net.addHost('r1', ip=None)    # the router

# 2. Physical links
net.addLink(h1, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=400)    # s1-eth0
net.addLink(h2, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=400)    # s1-eth1
net.addLink(h3, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=400)    # s1-eth2
net.addLink(h4, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=400)    # s1-eth3
net.addLink(s1, r1, cls=BufferLink, bw=100, delay='10ms', buffer=400)    # s1-eth4 - r1-eth0, the trunk

net.start()

# 3. The switch, as in 03
s1.cmd('ip link add link s1-eth4 name s1-eth4.10 type vlan id 10')
s1.cmd('ip link add link s1-eth4 name s1-eth4.20 type vlan id 20')
s1.cmd('ip link set s1-eth4.10 up')
s1.cmd('ip link set s1-eth4.20 up')
s1.cmd('ip link add brvlan10 type bridge')
s1.cmd('ip link add brvlan20 type bridge')
s1.cmd('ip link set s1-eth0 master brvlan10')       # h1 in VLAN 10
s1.cmd('ip link set s1-eth1 master brvlan10')       # h2 in VLAN 10
s1.cmd('ip link set s1-eth4.10 master brvlan10')    # trunk, VLAN 10
s1.cmd('ip link set s1-eth2 master brvlan20')       # h3 in VLAN 20
s1.cmd('ip link set s1-eth3 master brvlan20')       # h4 in VLAN 20
s1.cmd('ip link set s1-eth4.20 master brvlan20')    # trunk, VLAN 20
s1.cmd('ip link set brvlan10 up')
s1.cmd('ip link set brvlan20 up')

# 4. The router, as in 03
r1.cmd('ip link add link r1-eth0 name r1-eth0.10 type vlan id 10')
r1.cmd('ip link add link r1-eth0 name r1-eth0.20 type vlan id 20')
r1.cmd('ip link set r1-eth0.10 up')
r1.cmd('ip link set r1-eth0.20 up')
r1.cmd('ip addr add 10.0.10.254/24 dev r1-eth0.10')
r1.cmd('ip addr add 10.0.20.254/24 dev r1-eth0.20')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

# 5. IP configuration of the hosts, as in 03
h1.cmd('ip addr add 10.0.10.1/24 dev h1-eth0')
h1.cmd('ip route add default via 10.0.10.254')
h2.cmd('ip addr add 10.0.10.2/24 dev h2-eth0')
h2.cmd('ip route add default via 10.0.10.254')
h3.cmd('ip addr add 10.0.20.1/24 dev h3-eth0')
h3.cmd('ip route add default via 10.0.20.254')
h4.cmd('ip addr add 10.0.20.2/24 dev h4-eth0')
h4.cmd('ip route add default via 10.0.20.254')

# 6. RTT with the network empty
print('*** ping h1 -> h2, same VLAN: about 4 ms')
print(h1.cmd('ping -c 3 10.0.10.2'))
print('*** ping h1 -> h3, between VLANs: about 44 ms')
print(h1.cmd('ping -c 3 10.0.20.1'))

# 7. iperf TCP, 10 s each. With -R the server h1 sends, and the client measures what it receives.
h1.cmd('iperf -s > /dev/null &')
time.sleep(1)
print('*** iperf h1 -> h2, same VLAN: the trunk is not used')
print(h2.cmd('iperf -c 10.0.10.1 -R -t 10'))
print('*** iperf h1 -> h3, between VLANs: at most 100 Mbit/s, the trunk')
print(h3.cmd('iperf -c 10.0.10.1 -R -t 10'))
h1.cmd('kill %iperf')

# Try:
#   h1 iperf -s > /dev/null &
#   h3 iperf -c 10.0.10.1 -R -t 20 > /tmp/h3.log &
#   h4 iperf -c 10.0.10.1 -R -t 20        (two flows between VLANs share the trunk)
#   h3 cat /tmp/h3.log
#   s1 tc -s qdisc show dev s1-eth4       (pfifo: packets dropped by s1 at the start of the trunk)
CLI(net)
net.stop()
